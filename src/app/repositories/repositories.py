from datetime import datetime
from typing import Generic, TypeVar, Any, List, Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from pydantic import BaseModel, Field, parse_obj_as

# from logging_config import LoggerFactory

ModelType = TypeVar('ModelType')  # ORM 模型类型
RequestModelType = TypeVar('RequestModelType', bound=BaseModel)  # Pydantic 请求模型类型


# log = LoggerFactory.get_logger(__name__)


class Page(BaseModel):
    currentPage: Optional[int]
    pageSize: Optional[int] = Field(..., alias="pageSize")
    isMore: Optional[bool]
    startIndex: Optional[int]
    totalNum: Optional[int]
    totalPage: Optional[int]
    data: List[Optional[Dict]]

    class Config:
        populate_by_name = True  # 允许按字段名赋值


class AsyncBaseRepository(Generic[ModelType, RequestModelType]):
    def __init__(self, db: AsyncSession, model: ModelType):
        self.db = db
        self.model = model

    async def add(self, obj: RequestModelType) -> ModelType:
        """创建"""
        # log.info(f"Create RequestModelType Object:{obj.dict(exclude_unset=True)}")
        orm_obj = self.model(**obj.dict(exclude_unset=True))
        orm_obj.created_at = datetime.now()
        orm_obj.updated_at = datetime.now()
        self.db.add(orm_obj)
        await self.db.commit()
        await self.db.refresh(orm_obj)
        # log.info(f"Create RequestModelType success")
        return orm_obj

    async def add_all(self, objs: list[RequestModelType]) -> ModelType:
        """创建"""
        orm_objs = [self.model(**obj.dict(exclude_unset=True)) for obj in objs]
        self.db.add_all(orm_objs)

        await self.db.commit()
        for orm_obj in orm_objs:
            orm_obj.created_at = datetime.now()
            orm_obj.updated_at = datetime.now()
            await self.db.refresh(orm_obj)
        return orm_objs

    async def get_by_id(self, id: int) -> ModelType | None:
        """检索"""
        query = select(self.model).where(self.model.id == id)
        result = await self.db.execute(query)
        return result.scalars().first()

    async def modify(self, obj: RequestModelType) -> ModelType | None:
        """更新"""
        # log.info(f"Modify RequestModelType Object:{obj.dict(exclude_unset=True)}")
        existing_obj = await self.get_by_id(id=obj.id)
        existing_obj.updated_at = datetime.now()
        if existing_obj:
            for key, value in obj.dict(exclude_unset=True).items():
                setattr(existing_obj, key, value)
            await self.db.commit()
            await self.db.refresh(existing_obj)
        # log.info(f"Modify RequestModelType success")
        return existing_obj

    async def modify_all(self, objs: List[RequestModelType]) -> bool:

        orm_objs = [self.model(**obj.dict(exclude_unset=True)) for obj in objs]
        for orm in orm_objs:
            orm.created_at = datetime.now()
            orm.updated_at = datetime.now()
            await self.db.merge(orm)
        await self.db.commit()
        return True

    async def get_all(self, query: Any, obj: RequestModelType, responseModelType) -> Page | None:
        """
         分页查所有 并返回分页对象
        :param query: 查询条件
        :param obj: 查询参数
        :param responseModelType:  convert对象
        :return: ---> Page

        """
        # log.info(f"Query RequestModelType Object:{obj.dict(exclude_unset=True)}")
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

        items_data = [parse_obj_as(responseModelType, item.__dict__).dict() for item in items]
        return Page(total=total, currentPage=obj.current_page, pageSize=obj.page_size, data=items_data,
                    totalPage=total_pages, totalNum=total, isMore=obj.current_page < total_pages,
                    startIndex=obj.page_size * (obj.current_page - 1))

    async def select_all(self, query: Any, responseModelType) -> List | None:

        """
         分 并返回分页对象
        :param query: 查询条件
        :param obj: 查询参数
        :param responseModelType:  convert对象
        :return: ---> Page

        """
        # log.info(f"Query RequestModelType Object:{obj.dict(exclude_unset=True)}")
        # query = query.filter(self.model)

        # 执行查询
        result = await self.db.execute(query)

        items = result.scalars().all()
        items_data = [parse_obj_as(responseModelType, item.__dict__) for item in items]
        return items_data

    async def remove(self, id: int) -> ModelType | None:
        """删除"""
        # log.info(f"Remove id:{id}")
        obj = await self.get_by_id(id=id)
        if obj:
            obj.deleted_at = datetime.now()
            # await self.db.delete(obj)
            # log.info(f"Remove :{id} success")
            await self.db.commit()

        return True
