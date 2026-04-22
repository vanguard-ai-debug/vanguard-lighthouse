from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from src.config import env as EnvVariable

# SQLALCHEMY_DATABASE_URI = 'mysql+aiomysql://root:root@mysql-tst.spotter.ink:31070/spotter_e2e_test?charset=utf8'

SQLALCHEMY_DATABASE_URI = (
    f'mysql+aiomysql://{EnvVariable.DB_USERNAME}:{EnvVariable.DB_PASSWORD}@{EnvVariable.DB_HOST}:{EnvVariable.DB_PORT}/{EnvVariable.DB_DATABASE}?charset=utf8')
engine = create_async_engine(
    SQLALCHEMY_DATABASE_URI,
    echo=False,
    pool_size=20,
    max_overflow=30,
    pool_recycle=300,
    pool_timeout=30
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()


class MySqlContextManager:
    def __init__(self):
        self.db = SessionLocal()

    async def __aenter__(self):
        return self.db

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.db.close()


async def get_db():
    """
    获取数据库会话的依赖注入函数
    确保在异常情况下正确回滚事务，避免会话状态不一致
    """
    async with MySqlContextManager() as db:
        try:
            yield db
        except Exception as e:
            # 发生异常时回滚事务，防止会话处于不一致状态
            try:
                # 尝试回滚，如果会话已关闭会抛出异常，这是正常的
                await db.rollback()
            except Exception:
                # 如果回滚失败（可能因为会话已关闭），忽略错误
                # 这是正常的，因为会话管理器会在退出时关闭会话
                pass
            raise e
