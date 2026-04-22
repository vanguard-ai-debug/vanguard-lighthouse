from logging_config import LoggerFactory
from fastapi import Depends
from src.app.repositories.repositories import AsyncBaseRepository
from src.app.repositories.database_model import PerformanceTasks
from src.app.controller.schema.request.performance_model import (
    PerformanceCreateTaskReq, PerformanceTaskRunningReq, PerformanceTestRunningTaskReq)
from src.app.controller.schema.request.performance_model import PerformanceTestStatus
from sqlalchemy.ext.asyncio import AsyncSession
from src.app.database.database import get_db
from sqlalchemy import select
from typing import List
from logging_config import LoggerFactory
from datetime import datetime

logger = LoggerFactory.get_logger(__name__)

class PerformanceTasksRepository(AsyncBaseRepository[PerformanceTasks, PerformanceCreateTaskReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, PerformanceTasks)

    async def get_pending_task(self, request: PerformanceTaskRunningReq) -> List[PerformanceTestRunningTaskReq] | None:
        query = select(PerformanceTasks)
        if request.task_type:
            query = query.where(PerformanceTasks.task_type == request.task_type)
        if request.status:
            query = query.where(PerformanceTasks.status == request.status)
        return await self.select_all(query, PerformanceTestRunningTaskReq)

    async def update_task_status(self, task: PerformanceTestRunningTaskReq) -> bool:
        """更新任务状态
        
        Args:
            task (PerformanceTestRunningTaskReq): 任务对象
            
        Returns:
            bool: 更新是否成功
        """
        try:
            # 重新查询任务对象，确保获取最新状态并避免会话状态问题
            task_obj = await self.get_by_id(task.id)
            if task_obj:
                # 更新字段
                task_obj.status = task.status
                if hasattr(task, 'error_message'):
                    task_obj.error_message = task.error_message
                task_obj.updated_at = datetime.now()
                
                # 刷新对象以确保同步
                await self.db.flush()
                await self.db.commit()
                
                # 刷新对象以获取更新后的状态
                await self.db.refresh(task_obj)
                return True
            logger.warning(f"未找到任务对象，id={task.id}")
            return False
        except Exception as e:
            logger.error(f"更新任务状态失败：{e}", exc_info=True)
            # 关键修复：发生异常时必须回滚事务
            try:
                await self.db.rollback()
            except Exception as rollback_error:
                # 如果回滚也失败，记录错误但继续
                logger.error(f"回滚事务失败（会话可能已关闭）：{rollback_error}")
            return False