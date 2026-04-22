# -*- coding: utf-8 -*-
"""
@author Jan
@date 2025-03-14
@packageName 
@className feishu_client
@describe TODO
"""
import asyncio
import json

import httpx
import asyncio
import json
from typing import List, Text

import lark_oapi as lark
from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody

from lark_oapi.api.contact.v3 import *

from pydantic import BaseModel


class FeiShuClient:
    app_id = "cli_a6b737ca91f89013"
    app_secret = "ArjeedDLPjt5l9iLc9aY9plpYuo13WHR"

    def __init__(self):
        pass

    @staticmethod
    async def _check_error_response(response):
        assert response.status_code == 200
        response_json = response.json()

        if response_json["code"] != 0:
            raise Exception(response_json)
        return response_json

    @classmethod
    async def get_login_code(cls) -> str:
        """ 获取登录授权码"""
        url = 'https://open.feishu.cn/open-apis/authen/v1/authorize?'
        data = {"app_id": cls.app_id, "redirect_uri": "http://snaptest-web.tst.spotter.ink/#/login"}

        async with httpx.AsyncClient() as client:
            r = await client.get(url, params=data)
            return r.url

    @classmethod
    async def get_app_token(cls):
        """ 获取应用访问令牌"""
        url = "https://open.feishu.cn/open-apis/auth/v3/app_access_token/internal"
        header = {'Content-Type': 'application/json; charset=utf-8'}
        json = {
            "app_id": cls.app_id,
            "app_secret": cls.app_secret
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url=url, json=json, headers=header)
            return await cls._check_error_response(resp)

    @classmethod
    async def get_robots_chats(cls):
        """
        获取群聊机器人列表
        :return:  response.json() 返回示例
        {'code': 0, 'data': {'has_more': False, 'items': [
        {'avatar': 'https://s1-imfile.feishucdn.com/static-resource/v1/v3_00es_8f02a186-2713-43d7-938f-8e07d65440fg~?image_size=100x100&cut_type=&quality=&format=jpeg&sticker_format=.webp', 'chat_id': 'oc_2656a9ca9d973ddc5e3035a355466925', 'chat_status': 'normal', 'description': '', 'external': False, 'name': 'Jan个人群', 'owner_id': 'ou_58ae6af6f5f9cb4341f22a55a77187fa', 'owner_id_type': 'open_id', 'tenant_key': '1213ee37fb0e575d'}], 'page_token': ''}
         'msg': 'success'}
        """
        url = "https://open.feishu.cn/open-apis/im/v1/chats"

        headers = {
            'Authorization': 'Bearer t-g1045sfxC4ZOGQSJR3LF273IVGRDN76522A5DGES',  # 替换为实际的 access token
            'Content-Type': 'application/json; charset=utf-8'
        }
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            return await cls._check_error_response(response)

    async def send_message_to_user(cls, user_id, content):
        """批量发送消息给飞书用户
        @ param user_id: 用户ID
        @ param content: 消息内容
        @ return: 响应结果
        """
        token = cls.get_app_token()
        url = "https://open.feishu.cn/open-apis/message/v4/batch_send/"
        headers = {
            'Authorization': f'Bearer {token.get("tenant_access_token")}',
            'Content-Type': 'application/json; charset=utf-8'
        }
        data = {
            "open_ids": [
                "ou_58ae6af6f5f9cb4341f22a55a77187fa",
                # "ou_c0e88e9bc1155a78e9c39d1a0a95bb41"
            ],
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": "测试一下个人发送"
                    },
                    "template": "blue"
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "content": "测试一下个人发送",
                            "tag": "lark_md"
                        }
                    }
                ]
            }
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=data)
            return await cls._check_error_response(response)

    import json
    import requests

    @classmethod
    async def send_group_message(cls, message_text, access_token, at_open_id):
        url = "https://open.feishu.cn/open-apis/im/v1/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        params = {
            "receive_id_type": "chat_id"
        }
        # payload = {
        #     "receive_id": "oc_b81924d59833fb026f4a39ee64293aed",
        #     "msg_type": "text",
        #     "content": json.dumps({"text": message_text})
        # }
        payload = {
            "receive_id": "oc_b81924d59833fb026f4a39ee64293aed",
            "msg_type": "text",
            "content": json.dumps({
                "text": f"<at email=\"{at_open_id}\">Tom</at> {message_text}"
            })
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, params=params, json=payload)
            return await cls._check_error_response(response)
        # response = requests.post(url, headers=headers, params=params, data=json.dumps(payload))

        if response.status_code == 200:
            print("Message sent successfully!")
            print("Response:", response.json())
        else:
            print(f"Failed to send message. Status Code: {response.status_code}, Response: {response.text}")

    @classmethod
    async def send_alarm(cls, app_code, plan_name, router_path, alarm_users, error_msg):
        """
        发送巡检异常通知到群聊，并 @ 多个用户。

        :param app_code: 应用代码
        :param plan_name: 巡检计划名称
        :param router_path: 路由路径
        :param alarm_users: 需要 @ 的用户列表（邮箱列表）
        :param error_msg: 异常信息
        """
        # 构造 @ 多个用户的内容
        at_users = " ".join([f"<at email=\"{user}\"></at>" for user in alarm_users])

        data = {
            "config": {
                "wide_screen_mode": True
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": (
                            f"🍃 **应用**: {app_code} \n"
                            f"🍎 **巡检计划**: {plan_name} \n"
                            f"🏷️ **路由**: {router_path} \n"
                            f"❌ **异常原因**: {error_msg} \n"
                            f"**对应 QA 同学检查核对**: \n{at_users}"
                        ),
                        "tag": "lark_md"
                    }
                }
            ]
        }
        print(data)

        url = "https://open.feishu.cn/open-apis/im/v1/messages"
        headers = {
            "Authorization": f"Bearer t-g1043egCK6VMYEM3MBDSEVCQPFY6JUUUIFAA7QNN",  # 替换为你的 tenant_access_token
            "Content-Type": "application/json"
        }
        params = {
            "receive_id_type": "chat_id"
        }

        payload = {
            "receive_id": "oc_b81924d59833fb026f4a39ee64293aed",  # 替换为目标群的 chat_id
            "msg_type": "interactive",
            "content": json.dumps(data)

        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, params=params, json=payload)
            if response.status_code == 200:
                print("Message sent successfully!")
            else:
                print(f"Failed to send message. Status Code: {response.status_code}, Response: {response.text}")


class DialTestAlarm(BaseModel):
    receive_id: Optional[Text]
    alarm_users: list
    app_code: Optional[Text]
    plan_name: Optional[Text]
    router_path: Optional[Text]
    error_msg: Optional[Text]


class SendMessageToGroupRequest(BaseModel):
    receive_id_type: Optional[Text] = "chat_id"  # 接收者类型，可选值为"chat_id" "open_id"
    receive_id: Optional[Text]  # 接收者
    msg_type: Optional[Text] = "interactive"  # 消息类型，可选值为"text"、"interactive"、"share_chat"
    content: Optional[Dict]


class SendMessageToUserRequest(BaseModel):
    ids: List[str]  # 接收者 ID
    msg_type: Optional[Text]  # 消息类型，可选值为"text"、"interactive"、"share_chat"
    content: Optional[Text]


class FeishuSDKClient:
    app_id = "cli_a6b737ca91f89013"
    app_secret = "ArjeedDLPjt5l9iLc9aY9plpYuo13WHR"

    def __init__(self):
        self.client = lark.Client.builder().app_id(self.app_id).app_secret(
            self.app_secret).build()


    async def send_group_message(self, message: SendMessageToGroupRequest) -> None:
        """
            发送消息给用户 (群聊)
        :param SendMessageToUserRequest: message 对象
        """
        request = CreateMessageRequest.builder().receive_id_type(
            message.receive_id_type).request_body(
            CreateMessageRequestBody.builder().receive_id(message.receive_id).msg_type(
                message.msg_type).content(
                json.dumps(message.content)).build()).build()
        response = self.client.im.v1.message.create(request)
        if response.success():
            print("消息发送成功，message_id:", response.data.message_id)
        else:
            print(f"消息发送失败，错误码: {response.code}，错误信息: {response.msg}")




alarm = FeishuSDKClient()

if __name__ == '__main__':
# #     # {'app_access_token': 't-g1043eeQYPJD72VKZ4JYJMQYAJFX5OXORPQL3WMC', 'code': 0, 'expire': 4470, 'msg': 'ok',
# #     #  'tenant_access_token': 't-g1043eeQYPJD72VKZ4JYJMQYAJFX5OXORPQL3WMC'}
# #
#     print(asyncio.run(FeiShuClient.get_app_token()))
    print(asyncio.run(FeiShuClient.get_robots_chats()))
# #     # asyncio.run(FeiShuClient.send_group_message("ou_58ae6af6f5f9cb4341f22a55a77187fa", "t-g1043eeQYPJD72VKZ4JYJMQYAJFX5OXORPQL3WMC","jan。"))
# #
# #     # asyncio.run(FeiShuClient.send_alarm("test", "test", "test", ["jan.zhang@spotterio.com"], "test"))
# #     # oc_b81924d59833fb026f4a39ee64293aed
# #     # {"supply": {"OMS": [], "TMS": [], "WMS": []}}


