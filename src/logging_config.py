"""日志配置模块"""
import logging
import os
from pathlib import Path


def setup_logging(log_dir: str = None, log_level: str = "INFO"):
    """
    配置项目日志

    Args:
        log_dir: 日志目录，默认为项目根目录下的 logs/
        log_level: 日志级别，默认 INFO
    """
    if log_dir is None:
        log_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "logs"
        )

    # 确保日志目录存在
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    # 日志文件路径
    log_file = os.path.join(log_dir, "app.log")

    # 日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 清除现有 handlers
    root_logger.handlers.clear()

    # 控制台 Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(log_format, date_format))
    root_logger.addHandler(console_handler)

    # 文件 Handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(log_format, date_format))
    root_logger.addHandler(file_handler)

    return log_file


def get_logger(name: str) -> logging.Logger:
    """
    获取命名日志记录器

    Args:
        name: 日志记录器名称，通常用 __name__

    Returns:
        Logger 实例
    """
    return logging.getLogger(name)