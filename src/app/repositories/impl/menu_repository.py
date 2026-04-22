from typing import Any, List

from fastapi import Depends
from pydantic import parse_obj_as
from sqlalchemy import select, text, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.app.controller.schema.request.menu_model import WebE2eMenuAddReq, WebE2eMenuModifyReq, WebE2eMenuChildrenReq, \
    WebE2eMenuPageReq, WebE2eMenuReq
from src.app.controller.schema.request.performance_model import PerformanceCreateTaskAllReq
from src.app.database.database import get_db
from src.app.repositories.database_model import E2eMenu
from src.app.repositories.repositories import AsyncBaseRepository, Page, RequestModelType
from logging_config import LoggerFactory

log = LoggerFactory.get_logger(__name__)


class E2eMenuRepository(AsyncBaseRepository[E2eMenu, WebE2eMenuAddReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eMenu)


class E2eMenuModifyRepository(AsyncBaseRepository[E2eMenu, WebE2eMenuModifyReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eMenu)


class E2eMenuPageRepository(AsyncBaseRepository[E2eMenu, WebE2eMenuChildrenReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eMenu)

    async def page(self, req: WebE2eMenuPageReq) -> Page | None:
        query = select(E2eMenu)
        # 添加过滤条件
        if req.name:
            query = query.where(E2eMenu.name.like(f"%{req.name}%"))
        if req.path:
            query = query.where(E2eMenu.path.like(f"%{req.path}%"))
        if req.component:
            query = query.where(E2eMenu.component.like(f"%{req.component}%"))
        if req.is_active is not None:
            query = query.where(E2eMenu.is_active == req.is_active)
        if req.parent_id:
            query = query.where(E2eMenu.parent_id == req.parent_id)
        if req.app_code:
            query = query.where(E2eMenu.app_code == req.app_code)
        return await self.select_all(query, req, WebE2eMenuChildrenReq)

    async def select_all(self, query: Any, obj: RequestModelType, responseModelType) -> Page | None:
        """
         分页查所有 并返回分页对象
        :param query: 查询条件
        :param obj: 查询参数
        :param responseModelType:  convert对象
        :return: ---> Page

        """
        query = query.filter(self.model.deleted_at.is_(None))
        total_query = select(text("COUNT(*)")).select_from(query.subquery())
        total_result = await self.db.execute(total_query)
        total = total_result.scalar()
        total_pages = (total - 1) // obj.page_size + 1 if obj.page_size != 0 else 0

        # 添加分页逻辑
        query = query.limit(obj.page_size).offset(obj.page_size * (obj.current_page - 1))
        # 执行查询
        result = await self.db.execute(query)

        items = result.scalars().all()

        items_data = [parse_obj_as(responseModelType, item.__dict__) for item in items]

        items_data = await build_menu_tree(items_data)

        items_data = [item.dict() for item in items_data]

        return Page(total=total, currentPage=obj.current_page, pageSize=obj.page_size, data=items_data,
                    totalPage=total_pages, totalNum=total, isMore=obj.current_page < total_pages,
                    startIndex=obj.page_size * (obj.current_page - 1))



class E2eMenuAllRepository(AsyncBaseRepository[E2eMenu, PerformanceCreateTaskAllReq]):
    def __init__(self, db: AsyncSession = Depends(get_db)):
        super().__init__(db, E2eMenu)

    async def get_menu_by_app_code(self, req: PerformanceCreateTaskAllReq) -> List[E2eMenu] | None:
        query = (
            select(E2eMenu)
            .filter(self.model.deleted_at.is_(None))
            .where(E2eMenu.path.isnot(None))
            .where(E2eMenu.path != '-')
            .options(selectinload(E2eMenu.parent))
            .execution_options(populate_existing=True)
        )
        if req.app_code:
            query = query.where(E2eMenu.app_code == req.app_code)
        result = await self.db.execute(query)
        menus = result.scalars().unique().all()
        return menus

async def build_menu_tree(menu_list: List[WebE2eMenuChildrenReq]) -> List[WebE2eMenuChildrenReq]:
    if not menu_list:
        return []

    # 创建ID到菜单项的映射
    menu_dict = {menu.id: menu for menu in menu_list}
    root_menus = []

    # 遍历所有菜单项建立父子关系
    for menu in menu_dict.values():
        parent_id = menu.parentId

        # 处理有父节点的情况
        if parent_id is not None:
            if parent_id in menu_dict:
                parent_menu = menu_dict[parent_id]
                # 确保父节点的children列表已初始化
                if parent_menu.children is None:
                    parent_menu.children = []
                parent_menu.children.append(menu)  # 直接添加对象引用
        # 处理根节点情况
        else:
            root_menus.append(menu)  # 直接添加对象引用

    return root_menus