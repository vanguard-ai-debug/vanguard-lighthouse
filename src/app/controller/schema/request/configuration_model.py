from datetime import datetime
from typing import Union, Text, Dict, Optional, Any, List
from pydantic import BaseModel, Field
from src.app.controller.schema.request.account_model import AccountFeatures
from src.app.service.alarm_model import PerformanceAlarm
from enum import Enum

# 创建性能测试配置请求
class PerformanceConfigurationAddReq(BaseModel):
    name: Text = Field(..., description="配置名称")
    business_name: Text = Field(..., description="业务线名称")
    open_id: Text = Field(..., description="openId")
    cron: Text = Field(..., description="cron表达式")
    description: Text = Field(..., description="描述")
    app_code: Text = Field(..., description="平台代码")
    features: Dict[Text, Any] = Field(..., description="配置特性")
    is_active: int = Field(..., description="是否激活")


class PerformanceConfigurationPageReq(BaseModel):
    current_page: int = Field(..., description="页码")
    page_size: int = Field(..., description="每页条数")
    name: Optional[Text] = Field(None, description="名称")
    app_code: Optional[Text] = Field(None, description="平台代码")
    business_name: Optional[Text] = Field(None, description="业务线名称")
    description: Optional[Text] = Field(None, description="描述")
    is_active: Optional[int] = Field(None, description="是否激活")


class PerformanceConfigurationRes(BaseModel):
    id: int = Field(..., description="ID")
    name: Text = Field(..., description="名称")
    business_name: Text = Field(..., description="业务线名称")
    open_id: Text = Field(..., description="openId")
    cron: Text = Field(..., description="cron表达式")
    description: Text = Field(..., description="描述")
    app_code: Text = Field(..., description="平台代码")
    features: Dict[Text, Any] = Field(..., description="配置特性")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    deleted_at: Optional[datetime] = Field(None, description="删除时间")
    is_active: int = Field(..., description="是否激活")


class PerformanceConfigurationModifyReq(BaseModel):
    id: int = Field(..., description="ID")
    name: Text = Field(..., description="名称")
    business_name: Text = Field(..., description="业务线名称")
    open_id: Text = Field(..., description="openId")
    cron: Text = Field(..., description="cron表达式")
    description: Text = Field(..., description="描述")
    app_code: Text = Field(..., description="平台代码")
    features: Dict[Text, Any] = Field(..., description="配置特性")


class PerformanceConfigurationDeleteReq(BaseModel):
    id: int = Field(..., description="ID")