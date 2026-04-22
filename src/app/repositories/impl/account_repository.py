# -*- coding: utf-8 -*-
from typing import List

from fastapi import Depends
from pydantic import parse_obj_as
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.app.controller.schema.request.account_model import AccountPageReq, AccountAddReq, AccountModifyReq, AccountReq
from src.app.database.database import get_db
from src.app.repositories.database_model import E2eAccount
from src.app.repositories.repositories import AsyncBaseRepository, Page


class E2eAccountAddRepository(AsyncBaseRepository[E2eAccount, AccountAddReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eAccount)


class E2eAccountModifyRepository(AsyncBaseRepository[E2eAccount, AccountModifyReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eAccount)


class E2eAccountPageRepository(AsyncBaseRepository[E2eAccount, AccountPageReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eAccount)

    async def page(self, req: AccountPageReq) -> Page | None:
        query = select(E2eAccount)
        # 添加过滤条件
        if req.is_active is not None:
            query = query.where(E2eAccount.is_active == req.is_active)
        elif req.account_title:
            query = query.where(E2eAccount.account_title.like(f"%{req.account_title}%"))
        elif req.app_code:
            query = query.where(E2eAccount.app_code.like(f"%{req.app_code}%"))
        elif req.base_url:
            query = query.where(E2eAccount.base_url.like(f"%{req.base_url}%"))
        else:
            query = query.where(E2eAccount.deleted_at.is_(None))
        return await self.get_all(query, req, AccountReq)

    async def init_list(self, req: AccountPageReq) -> List[AccountReq] | None:
        query = select(E2eAccount)
        # 添加过滤条件
        if req.is_active is not None:
            query = query.where(E2eAccount.is_active == req.is_active)
            query = query.where(E2eAccount.deleted_at.is_(None))

            items = await self.db.execute(query)
            items = items.scalars().all()
            return [parse_obj_as(AccountReq, item.__dict__) for item in items]
        return []
