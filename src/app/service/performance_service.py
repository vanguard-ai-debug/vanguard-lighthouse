# -*- coding: utf-8 -*-

from src.app.repositories.database_model import PerformanceTasks
from src.app.service.performance_engine import PerformanceEngine
from src.app.repositories.impl.task_repository import PerformanceTasksRepository
from src.app.repositories.impl.report_repository import PerformanceReportsRepository
from src.app.controller.schema.request.performance_model import PerformanceTestStatus
from typing import List
import asyncio
from logging_config import LoggerFactory

logger = LoggerFactory.get_logger(__name__)


class PerformanceService:
    
    @classmethod
    async def run_performance_web_test(cls, task_list: List[PerformanceTasks],
                                       task_repository: PerformanceTasksRepository,
                                       report_repository: PerformanceReportsRepository):
        """
        WEB性能测试任务执行入口
        :param task_list: 性能测试任务列表
        :param kwargs: 其他参数
        """
        con_currency = min(5,len(task_list)) #根据任务数量动态调整并发数
        semaphore = asyncio.Semaphore(con_currency)

        async def process_task(action):
            async with semaphore:
                try:
                    result = await PerformanceEngine.performance_web_test_action(action, task_repository, report_repository)
                    return result
                except Exception as e:
                    logger.error(f"执行任务id:{action.id}失败: {e}")
                    return None

        logger.info("---提交后台执行WEB性能测试任务---")
        tasks = [process_task(action) for action in task_list]
        
        try:
            results = await asyncio.gather(*tasks)
            successful_tasks = [result for result in results if result is not None]
            if successful_tasks:
                task_ids = [task.id for task in task_list if task in successful_tasks]
                logger.info(f"性能测试后台任务组:{task_ids} 执行成功")
        except Exception as e:
            logger.error(f"Batch tasks execution failed: {str(e)}")
        

