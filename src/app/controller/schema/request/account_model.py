from typing import Union, Text, Dict, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class AccountFeatures(BaseModel):
    user: Union[Text] = Field(..., alias="user")
    password: Union[Text] = Field(..., alias="password")
    callbackUrl: Union[Text] = Field(..., alias="callbackUrl")
    features: Union[Dict, None] = Field(None, alias="features")
    defaultRouterPath: Union[Text] = Field(..., alias="defaultRouterPath")
    webAuthenticationPath: Union[Text] = Field(..., alias="webAuthenticationPath")
    apiAuthenticationPath: Union[Text] = Field(..., alias="apiAuthenticationPath")
    apiUrl: Union[Text] = Field(..., alias="apiUrl")


class AccountAddReq(BaseModel):
    account_title: Union[Text] = Field(..., alias="accountTitle")
    account_features: Union[AccountFeatures] = Field(..., alias="accountFeatures")
    base_url: Union[Text, None] = Field(default=None, alias="baseUrl")
    app_code: Union[Text] = Field(..., alias="appCode")
    is_active: Union[int] = Field(default=1, alias="isActive")

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class AccountModifyReq(BaseModel):
    id: Union[int] = Field(..., alias="id")
    account_title: Union[Text] = Field(..., alias="accountTitle")
    account_features: Union[AccountFeatures] = Field(..., alias="accountFeatures")
    base_url: Union[Text, None] = Field(default=None, alias="baseUrl")
    app_code: Union[Text] = Field(..., alias="appCode")
    is_active: Union[int] = Field(default=1, alias="isActive")

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class AccountPageReq(BaseModel):
    current_page: int = Field(..., alias="currentPage")
    page_size: int = Field(..., alias="pageSize")
    account_title: Union[Text, None] = Field(..., alias="accountTitle")
    base_url: Union[Text, None] = Field(default=None, alias="baseUrl")
    app_code: Union[Text, None] = Field(..., alias="appCode")
    is_active: Union[int, None] = Field(default=None, alias="isActive")

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class AccountReq(BaseModel):
    id: Union[int] = Field(..., alias="id")
    accountTitle: Union[Text] = Field(..., alias="account_title")
    accountFeatures: Union[AccountFeatures] = Field(..., alias="account_features")
    baseUrl: Union[Text, None] = Field(default=None, alias="base_url")
    appCode: Union[Text] = Field(..., alias="app_code")
    isActive: Union[int] = Field(alias="is_active")
    createdAt: Union[datetime] = Field(default=datetime.now(), alias="created_at")
    updatedAt: Union[datetime] = Field(default=datetime.now(), alias="updated_at")

    class Config:
        populate_by_name = True  # 允许按字段名赋值