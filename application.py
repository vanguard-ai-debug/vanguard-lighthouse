# -*- coding: utf-8 -*-
import asyncio
import json
import os
import socket
from contextlib import asynccontextmanager

import yaml
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from src.app.controller.performance_router import router as performance
from src.app.controller.configuration_router import router as configuration
from src.app.controller.account_router import router as account
from src.app.controller.menu_router import router as menu
from src.config import env as EnvVariable, SystemPath, env
from src.app.controller.schema.request.account_model import AccountPageReq
from src.fastapi_context import fastapi_context
from src.app.middleware.nacos_client import client
from src.app.service.performance_engine import PerformanceEngine
from src.app.service.process_cleaner import start_periodic_cleanup, setup_sigchld_handler
import httpx
import contextlib


def get_local_ip() -> str:
    """
    获取本机IP地址，使用多种方法尝试，避免主机名解析失败
    """
    # 方法1: 尝试从环境变量获取（如果配置了）
    ip_from_env = os.getenv("SERVER_IP") or os.getenv("HOST_IP")
    if ip_from_env:
        return ip_from_env
    
    # 方法2: 尝试使用socket.gethostbyname(socket.gethostname())
    try:
        hostname = socket.gethostname()
        ip = socket.gethostbyname(hostname)
        # 确保不是127.0.0.1（localhost）
        if ip != "127.0.0.1":
            return ip
    except (socket.gaierror, socket.herror, OSError):
        pass
    
    # 方法3: 通过连接外部地址获取本机IP（最可靠的方法）
    try:
        # 创建一个UDP socket，连接到一个远程地址（不会真正发送数据）
        # 这样可以获取本机的真实IP地址
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)  # 设置1秒超时，避免阻塞
        try:
            # UDP connect不会真正发送数据，只是设置目标地址
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and ip != "127.0.0.1" and not ip.startswith("169.254."):  # 排除localhost和链路本地地址
                return ip
        finally:
            s.close()
    except (OSError, socket.error, socket.timeout):
        pass
    
    # 方法4: 尝试从网络接口获取（需要netifaces库，可选）
    try:
        import netifaces  # type: ignore
        # 获取默认网关的接口
        gateways = netifaces.gateways()
        default_interface = gateways.get('default', {}).get(netifaces.AF_INET, {}).get('interface')
        if default_interface:
            addrs = netifaces.ifaddresses(default_interface).get(netifaces.AF_INET, [])
            if addrs and 'addr' in addrs[0]:
                ip = addrs[0]['addr']
                if ip != "127.0.0.1":
                    return ip
    except (ImportError, KeyError, IndexError, OSError, AttributeError):
        # netifaces 可能未安装或无法使用，忽略此错误
        pass
    
    # 方法5: 最后回退：如果以上都失败，使用localhost
    # 注意：这种情况下服务注册可能有问题，但至少应用可以启动
    logger = None
    try:
        from logging_config import LoggerFactory
        logger = LoggerFactory.get_logger(__name__)
    except Exception:
        pass
    
    if logger:
        logger.warning("无法自动检测本机IP地址，使用127.0.0.1。建议通过环境变量SERVER_IP配置。")
    else:
        print("警告: 无法自动检测本机IP地址，使用127.0.0.1。建议通过环境变量SERVER_IP配置。")
    
    return "127.0.0.1"


async def load_config(data_id, group):
    # 加载网关配置
    app.state = {
        'nacos-server-config': yaml.load(stream=client.get_config(data_id=data_id, group=group),
                                         Loader=yaml.FullLoader)}
    # 加载应用配置
    fastapi_context.add_context(context_key="playwright",
                                cookie=json.loads(client.get_config("spotter-aegis-e2e-cookie",EnvVariable.DEFAULT_GROUP)))


async def initializing_ra_registration_authority():
    # 加载网关配置
    await load_config(EnvVariable.GATEWAY_DATA_ID, EnvVariable.DEFAULT_GROUP)

    def on_config_change(cfg):
        # 当Nacos中的配置发生变化时，更新应用状态中的配置数据

        app.state = {'nacos-server-config': yaml.load(cfg['content'], Loader=yaml.FullLoader)}

    # def on_alarm_config_change(cfg):
    #     fastapi_context.add_context("config", alarm_config=json.loads(cfg['content']))

    def on_cookie_config_change(cfg):
        fastapi_context.add_context(context_key="playwright", cookie=json.loads(cfg['content']))
    #  监听变化
    client.add_config_watcher(EnvVariable.GATEWAY_DATA_ID, EnvVariable.DEFAULT_GROUP, cb=on_config_change)
    # 监听spotter-aegis-e2e 应用服务的变化
    client.add_config_watcher("spotter-aegis-e2e-cookie", EnvVariable.DEFAULT_GROUP, cb=on_cookie_config_change)
    # 监听 告警配置变化
    # client.add_config_watcher(EnvVariable.APPLICATION_NAME, EnvVariable.DEFAULT_GROUP, cb=on_alarm_config_change)

    # 获取本机IP地址（使用健壮的方法避免主机名解析失败）
    local_ip = get_local_ip()
    
    # 注册服务
    client.add_naming_instance(service_name=EnvVariable.APPLICATION_NAME,
                               ip=local_ip,
                               port=EnvVariable.PORT, heartbeat_interval=5)

    server_info = {
        EnvVariable.APPLICATION_NAME: local_ip + ':' + str(EnvVariable.PORT)}
    if app.state['nacos-server-config'][EnvVariable.APPLICATION_NAME] != server_info[
        EnvVariable.APPLICATION_NAME]:
        app.state['nacos-server-config'].update(server_info)
        # 推送最新地址到网关, 线下要注意，不要把本地地址推到网关里面去
        client.publish_config(EnvVariable.GATEWAY_DATA_ID, EnvVariable.DEFAULT_GROUP,
                              yaml.dump(app.state['nacos-server-config']))



@asynccontextmanager
async def init_scheduler(app: FastAPI):
    """初始化 提前加载"""
    os.makedirs(SystemPath.SNAPSHOT_PATH, exist_ok=True)
    
    # 关键修复：设置 SIGCHLD 信号处理器，用于自动回收僵尸进程
    # 这必须在应用启动时尽早调用，确保主进程能正确回收子进程
    try:
        setup_sigchld_handler()
    except Exception as e:
        from logging_config import LoggerFactory
        logger = LoggerFactory.get_logger(__name__)
        logger.warning(f"设置 SIGCHLD 信号处理器失败: {e}，将依赖定期清理机制")
    
    await initializing_ra_registration_authority()
    # 启动后台进程清理任务（每5分钟）
    cleanup_task = asyncio.create_task(start_periodic_cleanup(300))
    try:
        # 应用启动时即刻执行一次清理（start_periodic_cleanup 已包含首次执行）
        yield
    finally:
        # 关闭时取消清理任务
        try:
            cleanup_task.cancel()
            with contextlib.suppress(Exception):
                await cleanup_task
        except Exception:
            pass


app = FastAPI(root_path=f"/{EnvVariable.APPLICATION_NAME}", lifespan=init_scheduler)

origins = ["*"]

# 允许所有来源的跨域请求
app.add_middleware(
    CORSMiddleware,
    # 允许所有来源的跨域请求，你也可以设置为具体的域名来限制请求来源
    allow_origins=origins,
    # 参数设置为True表示允许携带身份凭证，如cookies
    allow_credentials=True,
    # 表示允许所有HTTP方法的请求
    allow_methods=["*"],
    # 表示允许所有请求头
    allow_headers=["*"]
)

# 注册API路由
app.include_router(performance)
app.include_router(configuration)
app.include_router(account)
app.include_router(menu)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app='application:app',
        host="0.0.0.0",
        port=8091, reload=False,
    )
