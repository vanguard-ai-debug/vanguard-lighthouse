# -*- coding: utf-8 -*-
import os
import asyncio
from functools import partial
import oss2
from src.config import env as config


def progress_callback(consumed_bytes, total_bytes, queue=None):
    if queue:
        loop = asyncio.get_event_loop()
        loop.call_soon_threadsafe(queue.put_nowait, (consumed_bytes, total_bytes))
    else:
        if total_bytes:
            percentage = int(100 * (consumed_bytes / total_bytes))
            print(f"Downloaded {consumed_bytes} bytes of {total_bytes} bytes ({percentage}%).")
        else:
            print(f"Downloaded {consumed_bytes} bytes.")


class AiliBabaOss:
    def __init__(self, secretId, secretKey, ossUrl, bucket):
        self.mFileLists = []
        self.auth = oss2.Auth(secretId, secretKey)
        self.link_url = ossUrl
        self.bucket = oss2.Bucket(self.auth, self.link_url, bucket)

    def recursive_search_files(self, path):
        for entry in os.listdir(path):
            full_path = os.path.join(path, entry)
            if os.path.isdir(full_path):
                self.recursive_search_files(full_path)
            else:
                self.mFileLists.append(full_path)

    # 同步方法
    def put_oss_file(self, oss_path, file_content):
        result = self.bucket.put_object(oss_path, file_content)
        return result.status == 200

    def get_oss_file(self, oss_path):
        return self.bucket.get_object(oss_path)

    def delete_oss_file(self, oss_path):
        self.bucket.delete_object(oss_path)

    def download_one_file(self, oss_path, save_dir):
        file_name = oss_path.split('/')[-1]
        save_path = os.path.join(save_dir, file_name)
        self.bucket.get_object_to_file(oss_path, save_path)

    # 异步方法
    async def async_put_oss_file(self, oss_path, file_content):
        loop = asyncio.get_running_loop()
        func = partial(self.bucket.put_object, oss_path, file_content)
        result = await loop.run_in_executor(None, func)
        return result.status == 200

    async def async_get_oss_file(self, oss_path):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.bucket.get_object, oss_path)

    async def async_delete_oss_file(self, oss_path):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self.bucket.delete_object, oss_path)

    async def async_download_one_file(self, oss_path, save_dir, progress_queue=None):
        file_name = oss_path.split('/')[-1]
        save_path = os.path.join(save_dir, file_name)
        os.makedirs(save_dir, exist_ok=True)

        # 包装回调函数以支持队列
        callback = partial(progress_callback, queue=progress_queue) if progress_queue else progress_callback
        func = partial(
            self.bucket.get_object_to_file,
            oss_path,
            save_path,
            progress_callback=callback
        )
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, func)

    # 批量上传文件夹（异步）
    async def async_upload_folder(self, local_path, oss_dir):
        self.mFileLists = []
        self.recursive_search_files(local_path)
        tasks = []
        loop = asyncio.get_running_loop()
        for local_file in self.mFileLists:
            relative_path = os.path.relpath(local_file, local_path)
            oss_path = os.path.join(oss_dir, relative_path).replace('\\', '/')

            # 异步读取文件内容
            with open(local_file, 'rb') as f:
                content = f.read()  # 注意：大文件需分块读取
            tasks.append(self.async_put_oss_file(oss_path, content))
        await asyncio.gather(*tasks)

    # 批量下载文件夹（异步）
    async def async_download_folder(self, oss_dir, local_dir, progress_queue=None):
        obj = oss2.ObjectIterator(self.bucket, prefix=oss_dir)
        keys = [item.key for item in obj if not item.key.endswith('/')]

        tasks = []
        for key in keys:
            relative_path = os.path.relpath(key, oss_dir)
            local_path = os.path.join(local_dir, relative_path)
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            task = self.async_download_one_file(key, local_path, progress_queue)
            tasks.append(task)
        await asyncio.gather(*tasks)


# 使用示例


async def progress_monitor(queue):
    while True:
        consumed, total = await queue.get()
        if total:
            print(f"进度: {consumed}/{total} ({consumed / total * 100:.2f}%)")
        else:
            print(f"已下载: {consumed} bytes")


ailiBabaOss = AiliBabaOss(config.OSS_SECRET_ID, config.OSS_SECRET_KEY, config.OSS_ENDPOINT, config.OSS_BUCKET_NAME)
