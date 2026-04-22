from typing import Union, Text, Dict, Optional, Any, List
from pydantic import BaseModel, Field
from datetime import datetime



class WebE2eMenuReq(BaseModel):
    id: int
    name: str
    parentId: Union[int, None] = Field(None, alias="parent_id")
    path: str
    component: str
    sortOrder: int = Field(..., alias="sort_order")
    isActive: int = Field(..., alias="is_active")
    appCode: str = Field(..., alias="app_code")

    createdAt: datetime = Field(..., alias="created_at")
    updatedAt: datetime = Field(..., alias="updated_at")

    class Config:
        populate_by_name = True  # 允许按字段名赋值
        from_attributes = True  # 新增配置，支持 from_orm 方法


class WebE2eMenuChildrenReq(BaseModel):
    id: int
    name: str
    parentId: Union[int, None] = Field(None, alias="parent_id")
    path: str
    component: str
    sortOrder: int = Field(..., alias="sort_order")
    isActive: int = Field(..., alias="is_active")
    appCode: str = Field(..., alias="app_code")
    children: Union[List["WebE2eMenuChildrenReq"], None] = None
    createdAt: datetime = Field(..., alias="created_at")
    updatedAt: datetime = Field(..., alias="updated_at")

    class Config:
        populate_by_name = True  # 允许按字段名赋值
        from_attributes = True  # 新增配置，支持 from_orm 方法


class WebE2eMenuAddReq(BaseModel):
    name: str
    parent_id: Union[int, None] = Field(None, alias="parentId")
    path: str
    component: str
    sort_order: int = Field(..., alias="sortOrder")
    app_code: str = Field(..., alias="appCode")
    is_active: int = Field(..., alias="isActive")

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class WebE2eMenuModifyReq(BaseModel):
    id: int
    name: str
    parent_id: Union[int, None] = Field(None, alias="parentId")
    path: str
    component: str
    sort_order: int = Field(..., alias="sortOrder")
    app_code: str = Field(..., alias="appCode")
    is_active: int = Field(..., alias="isActive")
    created_at: Union[datetime, None] = Field(..., alias="createdAt")
    updated_at: Union[datetime, None] = Field(..., alias="updatedAt")

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class WebE2eMenuPageReq(BaseModel):
    current_page: int = Field(..., alias="currentPage")
    page_size: int = Field(..., alias="pageSize")
    name: Union[str, None] = None
    path: Union[str, None] = None
    app_code: Union[str, None] = Field(..., alias="appCode")
    component: Union[str, None] = None
    parent_id: Union[int, None] = Field(None, alias="parentId")
    is_active: Union[int, None] = Field(None, alias="isActive")

    class Config:
        populate_by_name = True  # 允许按字段名赋值