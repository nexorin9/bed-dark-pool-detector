"""适配器基类"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any


class BaseAdapter(ABC):
    """数据适配器抽象基类"""

    def __init__(self, data_source: str):
        """
        初始化适配器

        Args:
            data_source: 数据源路径，支持文件路径或数据库连接串
        """
        self.data_source = data_source

    @abstractmethod
    def fetch_all(self) -> List[Dict[str, Any]]:
        """
        获取所有记录

        Returns:
            记录列表，每条记录为字典
        """
        pass

    @abstractmethod
    def fetch_by_dept(self, dept_name: str) -> List[Dict[str, Any]]:
        """
        按科室获取记录

        Args:
            dept_name: 科室名称

        Returns:
            该科室的记录列表
        """
        pass

    def _validate_dept(self, record: Dict[str, Any]) -> bool:
        """检查记录是否包含科室字段"""
        return "dept" in record
