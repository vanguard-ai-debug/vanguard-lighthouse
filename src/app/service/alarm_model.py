# -*- coding: utf-8 -*-
from pydantic import BaseModel, Field
class AlarmColor:
    ERROR = "red"
    WARNING = "yellow"
    INFO = "blue"


class PerformanceAlarm(BaseModel):
    open_id: str = Field(..., description="飞书openId")
    user_name: str = Field(..., description="用户名")

def performance_test_alarm_model(app_code: str, task_name: str, router_path: str, alarm_users: list, error_msg: str,
                          template: str = "yellow") -> dict:
    """
    发送巡检异常通知到群聊，并 @ 多个用户。
    :param app_code: 应用代码
    :param plan_name: 巡检计划名称
    :param router_path: 路由路径
    :param alarm_users: 需要 @ 的用户列表（邮箱列表）
    :param error_msg: 异常信息
    :param template: 模版 red yellow blue
    """
    at_users = " ".join([f"<at email=\"{user}\"></at>" for user in alarm_users])

    alarm_info = {
        "schema": "2.0",  # 声明卡片版本
        "header": {
            "title": {
                "tag": "plain_text",
                "content": "巡检异常通知"
            },
            "template": template
        },
        "config": {
            "wide_screen_mode": True
        },
        "body": {
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": (
                            f"🍃 **应用**: {app_code} \n"
                            f"🍎 **巡检计划**: {task_name} \n"
                            f"🏷️ **路由**: {router_path} \n"
                            f"❌ **异常原因**: {error_msg} \n"
                            f"{at_users}"
                        ),
                        "tag": "lark_md"
                    }
                }
            ]
        }
    }
    return alarm_info
