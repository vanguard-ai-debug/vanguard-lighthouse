import logging
import os
import sys
from typing import List, Optional


class AegisWebFormatter(logging.Formatter):
    """自定义日志格式化器"""

    def format(self, record):
        if record.name.startswith('spotter-aegis-perf') and len(record.name.split('.')) >= 2:
            record.name = record.name.split('.')[-2]
        return super().format(record)


class LoggerFactory:
    _instance = None
    _initialized = False

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self,
                 log_level: Optional[str] = None,
                 log_type: Optional[str] = None,
                 silence_libs: Optional[List[str]] = None):
        if not self._initialized:
            self._setup_logging(log_level, log_type, silence_libs)
            self._initialized = True

    def _setup_logging(self,
                       log_level: Optional[str],
                       log_type: Optional[str],
                       silence_libs: Optional[List[str]]):
        # 添加自定义日志级别
        self._add_result_level()

        # 配置参数处理
        log_type = log_type or os.getenv('AEGIS_WEB_LOGGING_TYPE', 'info').lower()
        self.log_level = log_level or os.getenv('AEGIS_WEB_LOGGING_LEVEL', 'info').upper()

        # 设置默认编码
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')

        # 配置根日志记录器
        root = logging.getLogger()
        root.handlers = []  # 清除已有处理器

        # 创建控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(self._create_formatter(log_type))
        console_handler.setLevel(self._get_handler_level(log_type))

        root.addHandler(console_handler)
        root.setLevel(self._get_actual_level(self.log_level))

        # 配置专用日志记录器
        self._setup_aegis_web_logger(console_handler)

        # 静音第三方库
        self._silence_libraries(silence_libs)

    def _add_result_level(self):
        """添加自定义RESULT日志级别"""
        try:
            self._add_logging_level('RESULT', 35)
        except AttributeError:
            pass  # 已存在时忽略

    @staticmethod
    def _add_logging_level(level_name: str, level_num: int):
        """动态添加日志级别"""
        if not hasattr(logging, level_name):
            method_name = level_name.lower()

            def log_for_level(self, message, *args, **kwargs):
                if self.isEnabledFor(level_num):
                    self._log(level_num, message, args, **kwargs)

            def log_to_root(message, *args, **kwargs):
                logging.log(level_num, message, *args, **kwargs)

            logging.addLevelName(level_num, level_name)
            setattr(logging, level_name, level_num)
            setattr(logging.getLoggerClass(), method_name, log_for_level)
            setattr(logging, method_name, log_to_root)

    def _create_formatter(self, log_type: str) -> logging.Formatter:
        """根据日志类型创建格式化器"""
        return AegisWebFormatter(
            '%(message)s' if log_type == 'result'
            else '%(levelname)-8s [%(name)s] %(message)s'
        )

    def _get_handler_level(self, log_type: str) -> int:
        """获取处理器的日志级别"""
        return logging.getLevelName('RESULT') if log_type == 'result' else self._get_actual_level(self.log_level)

    @staticmethod
    def _get_actual_level(level: str) -> int:
        """将字符串日志级别转换为数字"""
        try:
            return getattr(logging, level.upper())
        except AttributeError:
            return logging.INFO

    def _setup_aegis_web_logger(self, handler):
        """配置专用日志记录器"""
        logger = logging.getLogger('aegis-web')
        logger.propagate = False
        logger.addHandler(handler)
        logger.setLevel(self._get_actual_level(self.log_level))

    @staticmethod
    def _silence_libraries(libs: Optional[List[str]]):
        """静音第三方库日志"""
        default_libs = [
            'WDM', 'httpx', 'playwright', 'urllib3',
            'asyncio', 'langchain', 'openai', 'httpcore',
            'charset_normalizer', 'anthropic._base_client', 'PIL.PngImagePlugin'
        ]
        libraries = libs or default_libs

        for lib in libraries:
            logger = logging.getLogger(lib)
            logger.setLevel(logging.ERROR)
            logger.propagate = False

    @classmethod
    def get_logger(cls, name: str = None) -> logging.Logger:
        """获取配置好的日志记录器"""
        if not cls._instance or not cls._initialized:
            cls()  # 自动初始化
        return logging.getLogger(name or 'spotter-aegis-perf')

