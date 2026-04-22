# -*- coding: utf-8 -*-

from src.app.controller.schema.request.performance_model import PerformanceTestRunningTaskReq, PerformanceReportAddReq
from src.app.controller.schema.request.performance_model import PerformanceTestStatus
from src.fastapi_context import fastapi_context
from src.app.service.alarm_model import performance_test_alarm_model, AlarmColor
from src.app.middleware.feishu_client import alarm, SendMessageToGroupRequest
from src.app.middleware.oss_client import ailiBabaOss
from src.app.repositories.impl.task_repository import PerformanceTasksRepository
from src.app.repositories.impl.report_repository import PerformanceReportsRepository
from src.app.service.performance_report_engine import LighthouseAnalyzer
from logging_config import LoggerFactory
from src.app.service.process_cleaner import register_active_pid, unregister_active_pid

import subprocess
import asyncio
import json
import aiofiles
import os
import shutil
from pathlib import Path


logger = LoggerFactory.get_logger(__name__)

class PerformanceEngine:
    
    @classmethod
    async def _trigger_alarm(cls, performance: PerformanceTestRunningTaskReq, message: str, **kwargs) -> None:
        """
        触发告警
        """
        alarm_user = []
        config = fastapi_context.get_context("config").get("alarm_config", {})
        level = kwargs.get("level")

        if not config:
            logger.warning("报警配置未找到")
            return

        alarm_user_info = config.get(performance.alarm_features.openId, {})

        if not alarm_user_info:
            logger.warning(f"未获取到的{performance.alarm_features.openId} alarmUserInfo: {alarm_user_info}")

        if level == AlarmColor.ERROR:
            alarm_user.extend(
                alarm_user_info.get("alarmUserInfo").get(performance.alarm_features.userName, ["jan.zhang@spotterio.com"]))

        elif level == AlarmColor.WARNING:
            alarm_user.extend([])

        alarm_user.append(performance.alarm_features.userName)
        # 构建告警卡片
        content = performance_test_alarm_model(performance.app_code, performance.plan_name,
                                        performance.account_features.callbackUrl + performance.plan_actions.url,
                                        alarm_user,
                                        error_msg=message, template=level)

        # 构建报警消息对象
        message = SendMessageToGroupRequest(receive_id_type="chat_id", receive_id=performance.alarm_features.openId,
                                            content=content,
                                            msg_type="interactive")
        await alarm.send_group_message(message)

    @classmethod
    async def run_lighthouse_node(cls, url: str, cookies: list, options: dict, output_path: str) -> dict:
        """
        使用Node.js执行Lighthouse测试
        """
        try:
            script_path = Path(__file__).parent / "lighthouse_runner.js"
            
            options_str = json.dumps({
                'outputPath': output_path,
                'categories': options.get('categories', ['accessibility', 'best-practices', 'performance', 'seo']),
                'device': options.get('device', 'desktop'),
                'locale': options.get('locale', 'zh-CN'),
                'cookies': cookies
            })
            
            process = await asyncio.create_subprocess_exec(
                'node',
                str(script_path),
                url,
                options_str,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            try:
                if process.pid:
                    register_active_pid(process.pid, kind="lighthouse-node")
            except Exception:
                pass
            
            stdout, stderr = await process.communicate()
            stdout_str = stdout.decode() if stdout else ""
            stderr_str = stderr.decode() if stderr else ""
            
            logger.info(f"Lighthouse stdout: {stdout_str}")
            if stderr_str:
                logger.error(f"Lighthouse stderr: {stderr_str}")
            
            if process.returncode != 0:
                raise Exception(f"Lighthouse执行失败: {stderr_str}")
            
            try:
                result = json.loads(stdout_str)
            except json.JSONDecodeError as e:
                logger.error(f"JSON解析失败，输出内容: {stdout_str}")
                # 尝试提取JSON部分
                try:
                    # 查找JSON的开始和结束位置
                    start_idx = stdout_str.find('{')
                    end_idx = stdout_str.rfind('}') + 1
                    if start_idx >= 0 and end_idx > start_idx:
                        json_str = stdout_str[start_idx:end_idx]
                        result = json.loads(json_str)
                        logger.info(f"成功提取并解析JSON: {json_str[:100]}...")
                    else:
                        raise Exception(f"无法找到有效的JSON格式: {str(e)}")
                except json.JSONDecodeError:
                    raise Exception(f"解析Lighthouse输出失败: {str(e)}")

            if result['status'] != 'success':
                raise Exception(result.get('error', '未知错误'))

            # 读取JSON报告内容
            try:
                async with aiofiles.open(f"{output_path}.report.json", "r", encoding="utf-8") as f:
                    content = await f.read()
                    lh_result = json.loads(content)
            except Exception as e:
                logger.error(f"读取报告文件失败: {str(e)}")
                raise
                
            # 读取网络请求数据
            network_data = None
            try:
                async with aiofiles.open(f"{output_path}.network.json", "r", encoding="utf-8") as f:
                    content = await f.read()
                    logger.info(f"Network data content: {content[:200]}...") # 只打印前200个字符
                    network_data = json.loads(content)
            except Exception as e:
                logger.error(f"读取网络请求数据失败：{str(e)}")
                logger.error(f"文件路径：{output_path}.network.json")
                # 这里我们不抛出异常，因为网络数据是可选的
                
            return {
                'report_paths': result['reportPaths'],
                'lhr': lh_result,  # 完整的lighthouse结果
                'network_data': network_data  # 网络请求数据
            }
            
        except Exception as e:
            logger.error(f"执行Lighthouse Node脚本失败：{str(e)}")
            raise
        finally:
            try:
                if process and process.pid:
                    unregister_active_pid(process.pid)
            except Exception:
                pass

    @classmethod
    async def performance_web_test_action(cls, task: PerformanceTestRunningTaskReq,
                                          task_repository: PerformanceTasksRepository,
                                          report_repository: PerformanceReportsRepository):
        """_summary_
        执行性能测试任务
        Args:
            request (PerformanceTestRunningTaskReq): 性能测试任务请求
        Returns:
            PerformanceReportAddReq: 性能测试报告
        """
        logger.info(f"开始执行性能测试任务：{task.id} {task.url}")
        full_path = task.account_features.callbackUrl + task.url
        logger.info(f"full_path: {full_path}")

        # 初始化报告数据
        report_data = {
            'task_id': task.id,
            'configuration_id': task.configuration_id,
            'menu_id': task.menu_id,
            'url': full_path,
            'device': task.device,
            'categories': task.categories,
            'locale': task.locale,
            'performance_score': 0,
            'accessibility_score': 0,
            'best_practices_score': 0,
            'seo_score': 0,
            'report_path': "",
            'report_data': {},
            'task_status': PerformanceTestStatus.PASSED.value,
            'app_code': task.app_code,
            'api_data': {}
        }
        
        task_folder = None
        try:
            report = PerformanceReportAddReq(**report_data)
        except Exception as e:
            logger.error(f"初始化report出错: {e}")
            raise

        try:
            # 从上下文获取cookies
            cookie_key = f"{task.account_features.user}{task.account_features.password}{task.app_code}"
            cookies = fastapi_context.get_context('playwright').get('cookie').get(cookie_key)["cookies"]
            
            # 生成临时报告文件夹，使用任务ID创建独立文件夹
            base_folder = "./temp_report"
            task_folder = f"{base_folder}/task_{task.id}"
            os.makedirs(task_folder, exist_ok=True)
            output_path = f"{task_folder}/lhreport"

            try:
                # 执行Lighthouse测试
                logger.info(f"开始执行Lighthouse测试: {full_path}")
                logger.info(f"测试配置: device={task.device}, categories={task.categories}, locale={task.locale}")
                
                lighthouse_result = await cls.run_lighthouse_node(
                    full_path,
                    cookies,
                    {
                        'categories': task.categories,
                        'device': task.device,
                        'locale': task.locale,
                    },
                    output_path
                )
                
                logger.info(f"Lighthouse测试完成，处理结果")
                logger.info(f"性能分数: {lighthouse_result['lhr']['categories']['performance']['score']}")
                
                # 记录所有性能指标
                for metric, value in lighthouse_result['lhr']['audits'].items():
                    if isinstance(value, dict) and 'numericValue' in value:
                        logger.info(f"性能指标 {metric}: {value['numericValue']}")

                # 处理API请求数据
                if lighthouse_result.get('network_data'):
                    api_requests = []
                    total_api_time = 0
                    slowest_api = None
                    slowest_time = 0

                    API_PREFIXES = [
                        "https://api.spotterio.com",
                        "https://api.dev.spotterio.com",
                        "https://api.tst.spotterio.com"
                    ]
                    for req in lighthouse_result['network_data']['requests']:
                        # 检查是否以任一 API 前缀开头
                        if any(req['url'].startswith(prefix) for prefix in API_PREFIXES) and req['method']!="OPTIONS":
                            api_requests.append({
                                'url': req['url'],
                                'method': req['method'],
                                'status': req['status'],
                                'duration': req['duration'],
                                'size': req.get('size', 0),
                                'timing': req.get('timing', {})
                            })
                            total_api_time += req['duration']
                            
                            if req['duration'] > slowest_time:
                                slowest_time = req['duration']
                                slowest_api = req['url']

                    if api_requests:  # 只有当有API请求时才创建数据
                        report.api_data = {
                            'total_api_requests': len(api_requests),
                            'total_api_time': total_api_time,
                            'average_api_time': total_api_time / len(api_requests),
                            'slowest_api': {
                                'url': slowest_api,
                                'duration': slowest_time
                            },
                            'api_details': api_requests
                        }
                        
                        logger.info(f"API请求统计：总请求数={len(api_requests)}, 总耗时={total_api_time}ms")
                        if slowest_api:
                            logger.info(f"最慢的API请求：{slowest_api}, 耗时={slowest_time}ms")

                # 更新报告数据（保存完整Lighthouse结果而非仅categories）
                report.report_data = LighthouseAnalyzer(lighthouse_result['lhr']).analyze()
                report.report_path = lighthouse_result['report_paths']['html'][2:]
                report.performance_score = lighthouse_result['lhr']['categories']['performance']['score']
                report.accessibility_score = lighthouse_result['lhr']['categories'].get('accessibility', {}).get('score')
                report.best_practices_score = lighthouse_result['lhr']['categories'].get('best-practices', {}).get('score')
                report.seo_score = lighthouse_result['lhr']['categories'].get('seo', {}).get('score')

                # 上传报告到OSS
                async with aiofiles.open(report.report_path, "rb") as f:
                    report_content = await f.read()
                await ailiBabaOss.async_put_oss_file(report.report_path, report_content)

                # 更新任务和报告状态
                task.status = PerformanceTestStatus.PASSED.value
                report.task_status = PerformanceTestStatus.PASSED.value
                
                # 更新任务状态
                if not await task_repository.update_task_status(task):
                    raise Exception("更新任务状态失败")
                
                # 创建报告
                if not await report_repository.create_report(report):
                    raise Exception("创建报告失败")

                logger.info(f"性能测试任务执行完成：{task.id} {full_path} 执行结果：{task.status}")
                return True

            except Exception as e:
                logger.error(f"执行性能测试任务失败：{e}")
                task.status = PerformanceTestStatus.FAILED.value
                task.error_message = str(e)
                
                # 更新任务失败状态
                try:
                    await task_repository.update_task_status(task)
                except Exception as update_error:
                    logger.error(f"更新任务失败状态时出错：{update_error}")
                
                # 发生错误时也要清理临时文件夹
                if os.path.exists(task_folder):
                    try:
                        shutil.rmtree(task_folder)
                    except Exception as cleanup_error:
                        logger.error(f"清理临时文件夹失败：{cleanup_error}")
                
                return False
            
            finally:
                # 清理临时文件 - 只删除当前任务的文件夹
                if task_folder and os.path.exists(task_folder):
                    try:
                        # 等待一段时间确保文件操作完成
                        await asyncio.sleep(1)
                        shutil.rmtree(task_folder)
                        logger.info(f"成功清理临时文件夹：{task_folder}")
                    except Exception as e:
                        logger.error(f"删除临时报告文件夹失败：{e}")

        except Exception as e:
            logger.error(f"执行性能测试任务失败：{e}")
            task.status = PerformanceTestStatus.FAILED.value
            task.error_message = str(e)
            
            # 更新任务失败状态
            try:
                await task_repository.update_task_status(task)
            except Exception as update_error:
                logger.error(f"更新任务失败状态时出错：{update_error}")
            
            return False



        
