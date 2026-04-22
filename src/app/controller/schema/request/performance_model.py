from datetime import datetime
from typing import Union, Text, Dict, Optional, Any, List
from pydantic import BaseModel, Field
from src.app.controller.schema.request.account_model import AccountFeatures
from src.app.service.alarm_model import PerformanceAlarm
from enum import Enum


# 创建性能测试任务请求
class PerformanceCreateTaskReq(BaseModel):
    configuration_id: int = Field(..., description="配置ID")
    url: Text = Field(..., description="菜单ID列表（逗号分隔的字符串）")
    device: Text = Field(..., description="设备")
    categories: List[Text] = Field(..., description="类别")
    locale: Text = Field(..., description="语言")
    status: Text = Field(..., description="任务状态")
    error_message: Text = Field("", description="错误信息")
    report_path: Text = Field("", description="报告路径")
    account_features: Dict[Text, Any] = Field(..., description="账号特征")
    app_code: Text = Field(..., description="应用代码")
    task_type: Text = Field(..., description="任务类型")
    alarm_features: Optional[Dict[Text, Any]] = Field(None, description="告警特征")


# 批量创建性能测试任务请求
class PerformanceCreateTaskBatchReq(BaseModel):
    configuration_id: int = Field(..., description="配置ID")
    menu_datas: List[Dict[Text, Any]] = Field(..., description="菜单数据，包含id、path、name")
    device: Text = Field(..., description="设备")
    categories: List[Text] = Field(..., description="类别")
    locale: Text = Field(..., description="语言")
    status: Text = Field(..., description="任务状态")
    error_message: Text = Field("", description="错误信息")
    report_path: Text = Field("", description="报告路径")
    account_features: Dict[Text, Any] = Field(..., description="账号特征")
    app_code: Text = Field(..., description="应用代码")
    task_type: Text = Field(..., description="任务类型")
    alarm_features: Optional[Dict[Text, Any]] = Field(None, description="告警特征")


class PerformanceCreateTaskAllReq(BaseModel):
    app_code: Text = Field(..., description="应用代码")


# 运行性能测试任务请求
class PerformanceTaskRunningReq(BaseModel):
    status: Text = Field("Pending", description="状态")
    task_type: Union[Text, None] = Field("WEB", alias="task_type", description="任务类型")


# 性能测试任务执行请求
class PerformanceTestRunningTaskReq(BaseModel):
    id: Optional[int] = Field(None, description="任务ID")
    configuration_id: int = Field(..., description="配置ID")
    menu_id: int = Field(..., description="菜单ID")
    url: Text = Field(..., description="URL")
    device: Text = Field(..., description="设备")
    categories: List[Text] = Field(..., description="类别")
    locale: Text = Field(..., description="语言")
    status: Text = Field(..., description="任务状态")
    error_message: Any
    report_path: Any
    account_features: Optional[AccountFeatures] = Field(default=None, description="账号特征")
    app_code: Union[Text] = Field(..., description="应用代码")
    alarm_features: Union[PerformanceAlarm, None] = Field(default=None, description="告警特征")
    task_type: Text = Field(..., description="任务类型")



# 性能测试报告添加请求
class  PerformanceReportAddReq(BaseModel):
    task_id: int = Field(..., description="任务ID")
    configuration_id: int = Field(..., description="配置ID")
    menu_id: int = Field(..., description="菜单ID")
    url: Text = Field(..., description="URL")
    device: Text = Field(..., description="设备")
    categories: List[Text] = Field(..., description="类别")
    locale: Text = Field(..., description="语言")
    performance_score: float = Field(..., description="性能得分")
    accessibility_score: float = Field(..., description="可访问性得分")
    best_practices_score: float = Field(..., description="最佳实践得分")
    seo_score: float = Field(..., description="SEO得分")
    report_path: Any
    report_data: Dict[Text, Any] = Field(..., description="报告数据")
    task_status: Text = Field(..., description="任务状态")
    app_code: Text = Field(..., description="应用代码")
    api_data: Optional[Dict[Text, Any]] = Field(None, description="API性能数据")

# 性能测试报告列表查询请求Model
class PerformanceReportListReq(BaseModel):
    current_page: int = Field(..., description="页码")
    page_size: int = Field(..., description="每页条数")
    configuration_id: Union[int, None] = Field(None, description="任务ID")
    url: Union[Text, None] = Field(None, description="URL")
    device: Union[Text, None] = Field(None, description="设备")
    categories: Union[List[Text], None] = Field(None, description="类别")
    task_status: Union[Text, None] = Field(None, description="报告状态")
    app_code: Union[Text, None] = Field(None, description="应用代码")

# 性能报告通用返回——与数据库Model对应
class PerformanceReportRes(BaseModel):
    id: int = Field(..., description="ID")
    task_id: int = Field(..., description="任务ID")
    configuration_id: int = Field(..., description="配置ID")
    menu_id: int = Field(..., description="菜单ID")
    performance_score: Optional[float] = Field(None, description="性能得分")
    accessibility_score: Optional[float] = Field(None, description="可访问性得分")
    best_practices_score: Optional[float] = Field(None, description="最佳实践得分")
    seo_score: Optional[float] = Field(None, description="SEO得分")
    report_data: Optional[Dict[Text, Any]] = Field(None, description="报告数据")
    report_path: Optional[Text] = Field(None, description="报告路径")
    created_at: datetime = Field(..., description="创建时间")
    task_status: Optional[Text] = Field(None, description="任务状态")
    url: Text = Field(..., description="URL")
    device: Text = Field(..., description="设备")
    categories: List[Text] = Field(..., description="类别")
    locale: Text = Field(..., description="语言")
    deleted_at: Optional[datetime] = Field(None, description="删除时间")
    app_code: Union[Text, None] = Field(None, description="应用代码")
    api_data: Optional[Dict[Text, Any]] = Field(None, description="API数据")

    class Config:
        from_attributes = True  # 允许从ORM模型创建


class PerformanceLatestMetricsReq(BaseModel):
    app_code: Text = Field(..., description="应用代码")


class PerformanceMetricsRes(BaseModel):
    id: int = Field(..., description="ID")
    menu_id: int = Field(..., description="菜单ID")
    url: Text = Field(..., description="URL")
    device: Text = Field(..., description="设备")
    performance_score: Optional[float] = Field(None, description="性能得分")
    accessibility_score: Optional[float] = Field(None, description="可访问性得分")
    best_practices_score: Optional[float] = Field(None, description="最佳实践得分")
    seo_score: Optional[float] = Field(None, description="SEO得分")
    api_data: Optional[Dict[Text, Any]] = Field(None, description="API性能数据")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True  # 允许从ORM模型创建


class PerformanceDiagnosisReq(BaseModel):
    menu_id: int = Field(..., description="菜单ID")


class PerformanceTestStatus(Enum):
    PENDING = "Pending"
    PROCESSING = "Processing"
    PASSED = "Passed"
    FAILED = "Failed"
