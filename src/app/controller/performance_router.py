import httpx
from src.config import env
from fastapi import APIRouter, Depends, BackgroundTasks
from src.app.controller.schema.request.account_model import AccountPageReq
from src.app.controller.schema.request.performance_model import (
    PerformanceCreateTaskReq, 
    PerformanceTaskRunningReq, 
    PerformanceTestRunningTaskReq, 
    PerformanceReportListReq,
    PerformanceLatestMetricsReq,
    PerformanceDiagnosisReq,
    PerformanceCreateTaskBatchReq,
    PerformanceCreateTaskAllReq
)
from src.app.controller.schema.request.performance_model import PerformanceTestStatus
from src.app.controller.schema.response.response_model import BaseResponse
from src.app.repositories.impl.task_repository import PerformanceTasksRepository
from src.app.repositories.impl.report_repository import PerformanceReportsRepository
from src.app.repositories.impl.menu_repository import E2eMenuRepository, E2eMenuAllRepository
from src.app.repositories.impl.account_repository import E2eAccountPageRepository
import asyncio
from src.app.controller.schema.response.response_model import success_response_200, failed_response_500,error_response
from src.app.service.performance_service import PerformanceService
from logging_config import LoggerFactory

router = APIRouter()
logger = LoggerFactory.get_logger(__name__)


@router.post("/performance/create/task", response_model=BaseResponse, tags=["创建性能测试任务"])
async def create_performance_task(
    request: PerformanceCreateTaskReq,
    task_repository=Depends(PerformanceTasksRepository),
    menu_repository=Depends(E2eMenuRepository)
):
    try:
        tasks_created = []
        # 将url字符串转换为整数列表
        menu_ids = [int(id.strip()) for id in request.url.split(",")]
        for menu_id in menu_ids:
            # 获取菜单数据
            menu_data = await menu_repository.get_by_id(menu_id)
            # 创建一个新的请求对象，避免修改原始请求
            task_request = PerformanceTestRunningTaskReq(
                configuration_id=request.configuration_id,
                url=menu_data.path,  # 使用菜单的path
                device=request.device,
                categories=request.categories,
                locale=request.locale,
                status=request.status,
                error_message=request.error_message,
                report_path=request.report_path,
                account_features=request.account_features,
                app_code=request.app_code,
                task_type=request.task_type,
                alarm_features=request.alarm_features,
                menu_id=menu_id
            )
            # 创建任务
            task = await task_repository.add(task_request)
            tasks_created.append(task)
        return success_response_200(message=f"成功创建{len(tasks_created)}个任务")
    except Exception as e:
        return failed_response_500(message="创建任务失败", data=str(e))


@router.post("/performance/create/task/all", response_model=BaseResponse, tags=["创建所有性能测试任务"])
async def create_performance_task_all(
    request: PerformanceCreateTaskAllReq,
    task_repository=Depends(PerformanceTasksRepository),
    menu_repository=Depends(E2eMenuAllRepository),
    account_repository=Depends(E2eAccountPageRepository)
):
    App_code_to_account_id = {
        "Gmesh": 1,
        "SEVC": 4,
        "CRM": 6,
        "CSM": 7,
        "Developer": 9,
        "PLUT": 11,
        "DataVerse": 17,
        "GDS": 21,
    }
    if request.app_code:
        app_code = request.app_code
        tasks_created = []
        try:
            account = await account_repository.get_by_id(App_code_to_account_id[app_code])
            account_features = account.account_features
            menu_list = await menu_repository.get_menu_by_app_code(request)
            for menu in menu_list:
                task_request = PerformanceTestRunningTaskReq(
                    configuration_id=10086,
                    url=menu.path,
                    device="desktop",
                    categories=["performance", "accessibility", "best-practices", "seo"],
                    locale="zh-CN",
                    status="pending",
                    error_message="",
                    report_path="",
                    account_features=account_features,
                    app_code=request.app_code,
                    task_type="WEB",
                    alarm_features=None,
                    menu_id=menu.id
                )
                task = await task_repository.add(task_request)
                tasks_created.append(task)
            return success_response_200(message=f"成功创建{len(tasks_created)}个任务")
        except Exception as e:
            return failed_response_500(message=f"创建任务失败，应用代码: {request.app_code} ", data=str(e))
    else:
        return failed_response_500(message="创建任务失败，应用代码不能为空")

@router.post("/performance/task/running", response_model=BaseResponse, tags=["执行性能测试任务"])
async def run_performance_task(
    request: PerformanceTaskRunningReq,
    background_tasks: BackgroundTasks,
    task_repository=Depends(PerformanceTasksRepository),
    report_respository=Depends(PerformanceReportsRepository)
):
    datas = await task_repository.get_pending_task(request)
    menu_ids = [data.menu_id for data in datas]
    logger.info(f"获取到待执行的性能测试任务: {menu_ids}，总计为{len(datas)}条")
    for data in datas:
        data.status = PerformanceTestStatus.PROCESSING.value
    await task_repository.modify_all(datas)
    await asyncio.sleep(0.5)
    if request.task_type == "WEB":
        logger.info("---开始提交执行WEB性能测试任务---")
        background_tasks.add_task(PerformanceService.run_performance_web_test,
                                  datas,task_repository,report_respository)
    elif request.task_type == "API":
        pass
    else:
        return error_response(400, "taskType任务类型错误")
    return success_response_200(message="任务提交执行成功")

@router.post("/performance/report/list", response_model=BaseResponse, tags=["获取性能测试报告列表"])
async def get_performance_report_list(
    request: PerformanceReportListReq,
    report_repository=Depends(PerformanceReportsRepository)
):
    try:
        reports = await report_repository.list(request)
        return success_response_200(message="获取性能测试报告列表成功", data=reports)
    except Exception as e:
        return failed_response_500(message="获取性能测试报告列表失败", data=str(e))
    
@router.post("/performance/latest", response_model=BaseResponse, tags=["获取性能测试最新指标"])
async def get_performance_latest_metrics(
    request: PerformanceLatestMetricsReq,
    report_repository=Depends(PerformanceReportsRepository)
):
    try:
        data = await report_repository.get_latest_metrics(request)
        return success_response_200(message="获取性能测试最新指标成功", data=data)
    except Exception as e:
        return failed_response_500(message="获取性能测试最新指标失败", data=str(e))
    
@router.post("/performance/diagnosis", response_model=BaseResponse, tags=["获取性能分析详情"])
async def get_performance_diagnosis(
    request: PerformanceDiagnosisReq,
    report_repository=Depends(PerformanceReportsRepository)
):
    try:
        data = await report_repository.get_performance_diagnosis(request)
        return success_response_200(message="获取性能分析详情成功", data=data)
    except Exception as e:
        return failed_response_500(message="获取性能分析详情失败", data=str(e))
    
@router.post("/performance/create/batch", response_model=BaseResponse, tags=["批量创建性能测试任务"])
async def create_performance_task_batch(
    request: PerformanceCreateTaskBatchReq,
    task_repository=Depends(PerformanceTasksRepository),
):
    tasks_created = []
    try:
        for menu_data in request.menu_datas:
            menu_id = menu_data['id']
            path = menu_data['path']
            task_request = PerformanceTestRunningTaskReq(
                configuration_id=request.configuration_id,
                url=path,  # 使用菜单的path
                device=request.device,
                categories=request.categories,
                locale=request.locale,
                status=request.status,
                error_message=request.error_message,
                report_path=request.report_path,
                account_features=request.account_features,
                app_code=request.app_code,
                task_type=request.task_type,
                alarm_features=request.alarm_features,
                menu_id=menu_id
            )
            # 创建任务
            task = await task_repository.add(task_request)
            tasks_created.append(task)
        return success_response_200(message=f"成功创建{len(tasks_created)}个任务")
    except Exception as e:
        return failed_response_500(message="创建任务失败", data=str(e))

