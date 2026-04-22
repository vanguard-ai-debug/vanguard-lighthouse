from fastapi import APIRouter, Depends
from src.app.controller.schema.request.menu_model import WebE2eMenuPageReq
from src.app.repositories.impl.menu_repository import E2eMenuPageRepository
from src.app.controller.schema.response.response_model import BaseResponse
from src.app.controller.schema.response.response_model import success_response_200, failed_response_500,error_response

from logging_config import LoggerFactory
router = APIRouter()
logger = LoggerFactory.get_logger(__name__)


@router.post("/menu/list", response_model=BaseResponse, tags=["菜单管理"])
async def get_e2e_menu(request: WebE2eMenuPageReq,
                          repository: E2eMenuPageRepository = Depends(E2eMenuPageRepository)):
    page = await repository.page(request)

    return success_response_200(data=page)