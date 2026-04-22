# -*- coding: utf-8 -*-


from typing import Union, Optional, Any
from pydantic import BaseModel


class BaseResponse(BaseModel):
    # resp: Dict
    code: int
    message: str
    data: Union[Any] = None


def success_response_200(data: Optional[Any] = None, message: str = "success") -> BaseResponse:
    return BaseResponse(code=200, message=message, data=data)


def failed_response_500(message: str, data: Optional[Any] = None) -> BaseResponse:
    return BaseResponse(code=500, data=data, message=message)


def error_response(code: int, message: str, data: Optional[Any] = None) -> BaseResponse:
    return BaseResponse(code=code, data=data, message=message)
