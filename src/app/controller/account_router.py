from fastapi import APIRouter, Depends
from src.app.controller.schema.request.account_model import AccountPageReq
from src.app.controller.schema.response.response_model import BaseResponse, success_response_200, failed_response_500,error_response
from src.app.repositories.impl.account_repository import E2eAccountPageRepository
from logging_config import LoggerFactory
router = APIRouter()
logger = LoggerFactory.get_logger(__name__)


@router.post("/account/list", response_model=BaseResponse, tags=["账号管理"])
async def page_e2e_account(request: AccountPageReq, repository=Depends(E2eAccountPageRepository)):
    data = await repository.page(request)
    return success_response_200(data=data)