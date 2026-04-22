import asyncio
from typing import Optional, List
from pydantic import BaseModel, Field


class PerformanceSessionState(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    base_url: Optional[str] = None
    callback_url: Optional[str] = None
    app_code: Optional[str] = None