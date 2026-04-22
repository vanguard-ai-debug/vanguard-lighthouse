# -*- coding: utf-8 -*-
import json
import logging
from http import HTTPStatus
from typing import Any
from urllib.error import HTTPError
from nacos import NacosClient as Nc
from src.config import env as config


class NacosClient(Nc):

    def __init__(self, server_addresses=config.NACOS_SERVER_ADDRESSES, endpoint=None, namespace=config.NAMESPACE,
                 ak=None, sk=None, username=config.NACOS_USERNAME,
                 password=config.NACOS_PASSWORD, logDir=None, log_level="INFO", log_rotation_backup_count=None):
        logging.getLogger("nacos").setLevel(logging.ERROR)
        super().__init__(server_addresses, endpoint, namespace, ak, sk, username, password, logDir, log_level,
                         log_rotation_backup_count)

    def get_nacos_config(self, data_id: str, group="DEFAULT_GROUP", timeout=None, no_snapshot=None) -> Any:
        """
        获取 nacos 配置，返回配置文件，需要读取配置文件后，再进行解析
        :param data_id:
        :param group:
        :return:
        """

        return self.get_config(data_id, group)

    def add_nacos_config_watcher(self, data_id: str, group="DEFAULT_GROUP", cb=None):
        """
        监听 nacos 配置，当配置文件发生变化时，会调用 cb 回调函数
        :param data_id:
        :param group:
        :param cb:
        :return:
        """
        self.add_config_watcher(data_id, group, cb)

    def registry_service(self, service_name: str, ip: str, port: int, cluster_name: str = "DEFAULT",
                         namespace_id: str = "public", group_name: str = "DEFAULT_GROUP"):
        """
        注册服务
        :param service_name:
        :param ip:
        :param port:
        :param cluster_name:
        :param namespace_id:
        :param group_name:
        :return:
        """
        self.add_naming_instance(service_name, ip, port, cluster_name, namespace_id, group_name)

    def add_service_config_watcher(self, data_id, group="DEFAULT_GROUP", cb=None, content=None):
        """
        监听 nacos 配置，当配置文件发生变化时，会调用 cb 回调函数

        :param data_id:
        :param group:
        :param cb:
        :param content:
        :return:
        """
        self.add_config_watcher(data_id, group, cb)

    def publish_config(self, data_id, group, content, app_name=None, config_type="yaml", timeout=None):
        params = {
            "dataId": data_id,
            "group": group,
            # "content": "spotter-tests-link: 我无敌\nspotter-data-tesst: 123131\nspotter-task-maestro: 1231131\n\n",
            "content": content,
            # "appName": "spotter-edge-link",
            "desc": "",
            "type": config_type,
        }
        try:
            resp = self._do_sync_req("/nacos/v1/cs/configs", None, params, None,
                                     timeout or self.default_timeout, "POST")
            c = resp.read()

            return c == b"true"
        except HTTPError as e:
            if e.code == HTTPStatus.FORBIDDEN:

                raise Exception("Insufficient privilege.")
            else:
                raise Exception("Request Error, code is %s" % e.code)
        except Exception as e:
            raise e


client = NacosClient()


# print(json.loads(client.get_nacos_config("spotter-e2e-test")))