"""配置管理模块"""
import os
from pathlib import Path
from typing import Optional, Dict, Any
import yaml


class Config:
    """
    配置管理类

    支持从环境变量和 YAML 文件加载配置。
    环境变量优先级高于 YAML 文件。
    """

    # 默认配置值
    DEFAULTS = {
        "BED_DB_URL": "sqlite:///./data/beds.db",
        "API_PORT": 8000,
        "LOG_LEVEL": "INFO",
        "REFRESH_INTERVAL_SECONDS": 30,
        "DATA_DIR": "./data",
        "ENABLE_DARK_POOL_DETECTION": True,
        "DARK_POOL_THRESHOLD": 3,
        "DARK_POOL_INFECTION_RATIO_THRESHOLD": 0.5,
        "CONFIG_FILE": "config.yaml",
    }

    def __init__(self):
        self.bed_db_url: str = self.DEFAULTS["BED_DB_URL"]
        self.api_port: int = self.DEFAULTS["API_PORT"]
        self.log_level: str = self.DEFAULTS["LOG_LEVEL"]
        self.refresh_interval_seconds: int = self.DEFAULTS["REFRESH_INTERVAL_SECONDS"]
        self.data_dir: str = self.DEFAULTS["DATA_DIR"]
        self.enable_dark_pool_detection: bool = self.DEFAULTS["ENABLE_DARK_POOL_DETECTION"]
        self.dark_pool_threshold: int = self.DEFAULTS["DARK_POOL_THRESHOLD"]
        self.dark_pool_infection_ratio_threshold: float = self.DEFAULTS["DARK_POOL_INFECTION_RATIO_THRESHOLD"]
        self.config_file: str = self.DEFAULTS["CONFIG_FILE"]
        self._yaml_config: Dict[str, Any] = {}

    @classmethod
    def load_from_env(cls) -> "Config":
        """
        从环境变量加载配置

        Returns:
            Config 实例
        """
        config = cls()

        # 数据库连接
        if os.environ.get("BED_DB_URL"):
            config.bed_db_url = os.environ["BED_DB_URL"]

        # API 端口
        if os.environ.get("API_PORT"):
            try:
                config.api_port = int(os.environ["API_PORT"])
            except ValueError:
                pass

        # 日志级别
        if os.environ.get("LOG_LEVEL"):
            config.log_level = os.environ["LOG_LEVEL"]

        # 刷新间隔
        if os.environ.get("REFRESH_INTERVAL_SECONDS"):
            try:
                config.refresh_interval_seconds = int(os.environ["REFRESH_INTERVAL_SECONDS"])
            except ValueError:
                pass

        # 数据目录
        if os.environ.get("DATA_DIR"):
            config.data_dir = os.environ["DATA_DIR"]

        # 暗池检测开关
        if os.environ.get("ENABLE_DARK_POOL_DETECTION"):
            config.enable_dark_pool_detection = os.environ["ENABLE_DARK_POOL_DETECTION"].lower() in ("true", "1", "yes")

        # 暗池阈值
        if os.environ.get("DARK_POOL_THRESHOLD"):
            try:
                config.dark_pool_threshold = int(os.environ["DARK_POOL_THRESHOLD"])
            except ValueError:
                pass

        # 配置文件路径
        if os.environ.get("CONFIG_FILE"):
            config.config_file = os.environ["CONFIG_FILE"]

        return config

    @classmethod
    def load_from_yaml(cls, yaml_path: Optional[str] = None) -> "Config":
        """
        从 YAML 文件加载配置

        Args:
            yaml_path: YAML 文件路径，默认使用 config.yaml

        Returns:
            Config 实例
        """
        # 先从环境变量加载
        config = cls.load_from_env()

        # 确定 YAML 文件路径
        if yaml_path is None:
            yaml_path = config.config_file

        yaml_path_obj = Path(yaml_path)
        if not yaml_path_obj.exists():
            return config

        # 读取 YAML 配置
        try:
            with open(yaml_path_obj, "r", encoding="utf-8") as f:
                yaml_config = yaml.safe_load(f) or {}
        except Exception:
            return config

        config._yaml_config = yaml_config

        # 数据库连接
        if yaml_config.get("database", {}).get("url"):
            config.bed_db_url = yaml_config["database"]["url"]

        # API 配置
        if yaml_config.get("api", {}).get("port"):
            config.api_port = yaml_config["api"]["port"]
        if yaml_config.get("api", {}).get("log_level"):
            config.log_level = yaml_config["api"]["log_level"]
        if yaml_config.get("api", {}).get("refresh_interval_seconds"):
            config.refresh_interval_seconds = yaml_config["api"]["refresh_interval_seconds"]

        # 数据目录
        if yaml_config.get("data", {}).get("dir"):
            config.data_dir = yaml_config["data"]["dir"]

        # 暗池检测配置
        if yaml_config.get("dark_pool", {}).get("enabled") is not None:
            config.enable_dark_pool_detection = yaml_config["dark_pool"]["enabled"]
        if yaml_config.get("dark_pool", {}).get("threshold") is not None:
            config.dark_pool_threshold = yaml_config["dark_pool"]["threshold"]
        if yaml_config.get("dark_pool", {}).get("infection_ratio_threshold") is not None:
            config.dark_pool_infection_ratio_threshold = yaml_config["dark_pool"]["infection_ratio_threshold"]

        return config

    def to_dict(self) -> Dict[str, Any]:
        """导出配置为字典"""
        return {
            "bed_db_url": self.bed_db_url,
            "api_port": self.api_port,
            "log_level": self.log_level,
            "refresh_interval_seconds": self.refresh_interval_seconds,
            "data_dir": self.data_dir,
            "enable_dark_pool_detection": self.enable_dark_pool_detection,
            "dark_pool_threshold": self.dark_pool_threshold,
            "dark_pool_infection_ratio_threshold": self.dark_pool_infection_ratio_threshold,
        }


# 全局配置实例（延迟加载）
_global_config: Optional[Config] = None


def get_config() -> Config:
    """获取全局配置实例"""
    global _global_config
    if _global_config is None:
        _global_config = Config.load_from_yaml()
    return _global_config


def reload_config() -> Config:
    """重新加载配置"""
    global _global_config
    _global_config = Config.load_from_yaml()
    return _global_config