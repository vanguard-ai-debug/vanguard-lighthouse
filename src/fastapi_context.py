# -*- coding: utf-8 -*-
import threading
from typing import Optional, Dict
from pydantic import BaseModel


# class PlaywrightSessionState(BaseModel):
#     username: Optional[str] = None
#     password: Optional[str] = None
#     base_url: Optional[str] = None
#     callback_url: Optional[str] = None
#     app_code: Optional[str] = None
# class PlaywrightSessionManager:
#     def __init__(self):
#         self.sessions: Dict[str, dict] = {}  # 存储账号与会话的映射
#         self.lock = threading.Lock()  # 确保线程安全

#     def get_session(self, account_id: str) -> Optional[dict]:
#         """获取指定账号的会话"""
#         with self.lock:
#             return self.sessions.get(account_id)

#     def add_session(self, account_id: str, cookies=None, cookies_path=None):
#         """添加或更新会话"""
#         with self.lock:
#             self.sessions[account_id] = {
#                 "cookies": cookies,
#                 "cookiesPath": cookies_path

#             }

#     def remove_session(self, account_id: str):
#         """移除会话"""
#         with self.lock:
#             if account_id in self.sessions:
#                 # 关闭浏览器上下文和页面
#                 del self.sessions[account_id]

class FastAPIContextManager:
    def __init__(self):
        self.context: Dict[str, dict] = {}  # 存储账号与会话的映射
        self.lock = threading.Lock()  # 确保线程安全

    def get_context(self, context_key: str) -> Optional[dict]:
        with self.lock:
            return self.context.get(context_key)

    def add_context(self, context_key: str, **kwargs):
        """添加、更新上下文"""
        with self.lock:
            self.context[context_key] = kwargs

    def remove_context(self, context_key: str):
        """移除上下文"""
        with self.lock:
            if context_key in self.context:
                # 关闭浏览器上下文和页面
                del self.context[context_key]


fastapi_context = FastAPIContextManager()
# session_manager = PlaywrightSessionManager()