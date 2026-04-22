from logging_config import LoggerFactory
from fastapi import Depends
from src.app.repositories.repositories import AsyncBaseRepository
from src.app.repositories.database_model import PerformanceReports
from src.app.controller.schema.request.performance_model import (
    PerformanceReportAddReq, 
    PerformanceReportListReq, 
    PerformanceReportRes,
    PerformanceMetricsRes,
    PerformanceLatestMetricsReq,
    PerformanceDiagnosisReq)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, func, and_
from sqlalchemy.sql import distinct
from src.app.database.database import get_db
from typing import List, Optional
from sqlalchemy.orm import load_only
from datetime import datetime
from src.app.controller.schema.request.performance_model import PerformanceTestRunningTaskReq
from logging_config import LoggerFactory
logger = LoggerFactory.get_logger(__name__)


class PerformanceReportsRepository(AsyncBaseRepository[PerformanceReports, PerformanceReportAddReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, PerformanceReports)

    async def list(self, req: PerformanceReportListReq) -> Optional[List[PerformanceReportRes]]:
        query = select(PerformanceReports)
        if req.configuration_id:
            query = query.where(PerformanceReports.configuration_id == req.configuration_id)
        if req.url:
            query = query.where(PerformanceReports.url.ilike(f"%{req.url}%"))
        if req.device:
            query = query.where(PerformanceReports.device == req.device)
        if req.categories:
            query = query.where(PerformanceReports.categories.contains(req.categories))
        if req.task_status:
            query = query.where(PerformanceReports.task_status == req.task_status)
        # 按报告id倒序排列
        query = query.order_by(PerformanceReports.id.desc())
        return await self.get_all(query, req, PerformanceReportRes)
    
    async def get_latest_metrics(self, req: PerformanceLatestMetricsReq) -> Optional[List[PerformanceMetricsRes]]:
        # 使用子查询获取每个menu_id的最新created_at
        latest_dates_subquery = (
            select(
                PerformanceReports.menu_id,
                func.max(PerformanceReports.created_at).label('max_created_at')
            )
            .where(
                and_(
                    PerformanceReports.app_code == req.app_code,
                    PerformanceReports.deleted_at.is_(None)
                )
            )
            .group_by(PerformanceReports.menu_id)
            .subquery()
        )

        # 主查询：使用 load_only 只加载需要的字段
        query = (
            select(PerformanceReports)
            .options(
                load_only(
                    PerformanceReports.id,
                    PerformanceReports.menu_id,
                    PerformanceReports.url,
                    PerformanceReports.device,
                    PerformanceReports.performance_score,
                    PerformanceReports.accessibility_score,
                    PerformanceReports.best_practices_score,
                    PerformanceReports.seo_score,
                    PerformanceReports.created_at,
                    PerformanceReports.api_data
                )
            )
            .join(
                latest_dates_subquery,
                and_(
                    PerformanceReports.menu_id == latest_dates_subquery.c.menu_id,
                    PerformanceReports.created_at == latest_dates_subquery.c.max_created_at
                )
            )
            .where(PerformanceReports.app_code == req.app_code)
        )

        return await self.select_all(query, PerformanceMetricsRes)
    
    async def get_performance_diagnosis(self, req: PerformanceDiagnosisReq) -> Optional[List[PerformanceMetricsRes]]:
        # 查询指定menu_id的最近十次记录
        query = (
            select(PerformanceReports)
            .options(
                load_only(
                    PerformanceReports.id,
                    PerformanceReports.menu_id,
                    PerformanceReports.url,
                    PerformanceReports.device,
                    PerformanceReports.performance_score,
                    PerformanceReports.accessibility_score,
                    PerformanceReports.best_practices_score,
                    PerformanceReports.seo_score,
                    PerformanceReports.created_at,
                    PerformanceReports.api_data
                )
            )
            .where(
                and_(
                    PerformanceReports.menu_id == req.menu_id,
                    PerformanceReports.deleted_at.is_(None)
                )
            )
            .order_by(PerformanceReports.created_at.desc())
            .limit(10)
        )
        return await self.select_all(query, PerformanceMetricsRes)

    async def create_report(self, report: PerformanceReportAddReq) -> bool:
        """创建报告并更新任务状态
        
        Args:
            task (PerformanceTestRunningTaskReq): 任务对象
            report (PerformanceReportAddReq): 报告对象
            
        Returns:
            bool: 操作是否成功
        """
        try:
            # 创建新的报告对象
            report_obj = self.model(**report.dict(exclude_unset=True))
            report_obj.created_at = datetime.now()
            
            # 添加到会话
            self.db.add(report_obj)
            await self.db.flush()
            await self.db.commit()
            return True
        except Exception as e:
            logger.error(f"创建报告失败：{e}", exc_info=True)
            # 发生错误时回滚事务
            try:
                await self.db.rollback()
            except Exception as rollback_error:
                # 如果回滚也失败，记录错误但继续
                logger.error(f"回滚事务失败（会话可能已关闭）：{rollback_error}")
            return False
        
