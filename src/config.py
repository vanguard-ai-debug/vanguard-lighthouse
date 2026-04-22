import os
from typing import Union
from pydantic_settings import BaseSettings


class SystemPath:
    _SLASH = os.sep
    # 项目路径
    SYSTEM_RUN_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # 日志路径
    ENV_FILE_PATH = os.path.join(SYSTEM_RUN_PATH, ".env")

    # COOKIES_PATH = os.path.join(SYSTEM_RUN_PATH, "screenshot")
    SNAPSHOT_PATH = os.path.join(SYSTEM_RUN_PATH, "snapshot")


class EnvConfitSetting(BaseSettings):
    PORT: Union[int]
    # 数据库配置
    DB_HOST: Union[str]
    DB_PORT: Union[str]
    DB_USERNAME: Union[str]
    DB_PASSWORD: Union[str]
    DB_DATABASE: Union[str]
    # nacos 配置
    NACOS_SERVER_ADDRESSES: Union[str]
    NAMESPACE: Union[str]
    NACOS_USERNAME: Union[str]
    NACOS_PASSWORD: Union[str]
    APPLICATION_NAME: Union[str]
    SERVER_ADDRESSES: Union[str]

    # 网关配置
    GATEWAY_DATA_ID: Union[str]
    DEFAULT_GROUP: Union[str]

    # OSS 配置
    OSS_SECRET_ID: Union[str]
    OSS_SECRET_KEY: Union[str]
    OSS_ENDPOINT: Union[str]
    OSS_BUCKET_NAME: Union[str]

    # 飞书机器人配置
    FEISHU_ROBOT_URL: Union[str]
    FEISHU_ROBOT_SECRET: Union[str]

    TEST_PLATFORM_URL: Union[str]
    ANONYMIZED_TELEMETRY: Union[bool]

    class Config:
        env_file = SystemPath.ENV_FILE_PATH  # 如果你想要从 .env 文件中加载环境变量


env = EnvConfitSetting()