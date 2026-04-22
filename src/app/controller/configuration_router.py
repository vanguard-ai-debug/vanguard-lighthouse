from fastapi import APIRouter, Depends
from src.app.controller.schema.request.configuration_model import PerformanceConfigurationPageReq, PerformanceConfigurationAddReq, PerformanceConfigurationModifyReq, PerformanceConfigurationDeleteReq
from src.app.controller.schema.response.response_model import BaseResponse
from src.app.repositories.impl.configuration_repository import PerformanceConfigurationsRepository
from src.app.controller.schema.response.response_model import success_response_200, failed_response_500
from logging_config import LoggerFactory


router = APIRouter()
logger = LoggerFactory.get_logger(__name__)


@router.post("/config/create", response_model=BaseResponse, tags=["创建性能测试配置"])
async def create_performance_configuration(
   request: PerformanceConfigurationAddReq,
   configuration_repository=Depends(PerformanceConfigurationsRepository)
):
    try:
        await configuration_repository.add(request)
        return success_response_200(message="创建配置成功")
    except Exception as e:
        return failed_response_500(message="创建配置失败",data=str(e))


@router.post("/config/list", response_model=BaseResponse, tags=["获取性能测试配置分页列表"])
async def get_performance_configuration_list(
    request: PerformanceConfigurationPageReq,
    configuration_repository=Depends(PerformanceConfigurationsRepository)
):
    try:
        data = await configuration_repository.list(request)
        return success_response_200(message="获取配置列表成功",data=data)
    except Exception as e:
        return failed_response_500(message="获取配置列表失败",data=str(e))
    

@router.post("/config/edit", response_model=BaseResponse, tags=["编辑性能测试配置"])
async def edit_performance_configuration(
    request: PerformanceConfigurationModifyReq,
    configuration_repository=Depends(PerformanceConfigurationsRepository)
):
    try:
        await configuration_repository.modify(request)
        return success_response_200(message="编辑配置成功")
    except Exception as e:
        return failed_response_500(message="编辑配置失败",data=str(e))
    

@router.post("/config/delete", response_model=BaseResponse, tags=["删除性能测试配置"])
async def delete_performance_configuration(
    request: PerformanceConfigurationDeleteReq,
    configuration_repository=Depends(PerformanceConfigurationsRepository)
):
    try:
        await configuration_repository.remove(request.id)
        return success_response_200(message="删除配置成功")
    except Exception as e:
        return failed_response_500(message="删除配置失败",data=str(e))