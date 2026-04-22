from logging_config import LoggerFactory
from fastapi import Depends
from src.app.repositories.repositories import AsyncBaseRepository
from src.app.repositories.database_model import PerformanceConfigurations
from src.app.controller.schema.request.configuration_model import PerformanceConfigurationPageReq, PerformanceConfigurationAddReq, PerformanceConfigurationRes, PerformanceConfigurationModifyReq
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, func
from src.app.database.database import get_db



class PerformanceConfigurationsRepository(AsyncBaseRepository[PerformanceConfigurations, PerformanceConfigurationAddReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, PerformanceConfigurations)

    async def list(self, req: PerformanceConfigurationPageReq) -> list | None:
        query = select(PerformanceConfigurations)
        # 添加过滤条件
        if req.name:
            query = query.where(PerformanceConfigurations.name.ilike(f"%{req.name}%"))
        if req.app_code:
            query = query.where(PerformanceConfigurations.app_code == req.app_code)
        if req.business_name:
            query = query.where(PerformanceConfigurations.business_name == req.business_name)
        if req.description:
            query = query.where(PerformanceConfigurations.description.ilike(f"%{req.description}%"))
        if req.is_active is not None:
            query = query.where(PerformanceConfigurations.is_active == req.is_active)
        return await self.get_all(query, req, PerformanceConfigurationRes)
