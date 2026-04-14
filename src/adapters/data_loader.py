"""数据加载器模块"""
import os
from typing import Dict, List, Any, Optional
from .adapter_factory import create_all_adapters, create_adapter
from .base import BaseAdapter


class DataLoader:
    """
    统一数据加载器，调度三个适配器并合并数据

    Attributes:
        bed_adapter: 床位状态适配器
        discharge_adapter: 出院记录适配器
        transfer_adapter: 转科记录适配器
    """

    def __init__(self, data_dir: str = None):
        """
        初始化数据加载器

        Args:
            data_dir: 数据目录路径，默认为项目根目录下的 data/
        """
        if data_dir is None:
            data_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "data"
            )
        self.data_dir = data_dir
        self.bed_adapter = create_adapter("bed_status", data_dir)
        self.discharge_adapter = create_adapter("discharge", data_dir)
        self.transfer_adapter = create_adapter("transfer", data_dir)

    def load_all(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        加载所有数据

        Returns:
            包含三种数据的字典:
            - "beds": 床位状态列表
            - "discharges": 出院记录列表
            - "transfers": 转科记录列表
        """
        return {
            "beds": self.bed_adapter.fetch_all(),
            "discharges": self.discharge_adapter.fetch_all(),
            "transfers": self.transfer_adapter.fetch_all(),
        }

    def load_beds(self) -> List[Dict[str, Any]]:
        """加载床位数据"""
        return self.bed_adapter.fetch_all()

    def load_discharges(self) -> List[Dict[str, Any]]:
        """加载出院数据"""
        return self.discharge_adapter.fetch_all()

    def load_transfers(self) -> List[Dict[str, Any]]:
        """加载转科数据"""
        return self.transfer_adapter.fetch_all()

    def load_by_dept(self, dept_name: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        按科室加载所有相关数据

        Args:
            dept_name: 科室名称

        Returns:
            该科室相关的所有数据
        """
        return {
            "beds": self.bed_adapter.fetch_by_dept(dept_name),
            "discharges": self.discharge_adapter.fetch_by_dept(dept_name),
            "transfers": self.transfer_adapter.fetch_by_dept(dept_name),
        }

    def get_dept_list(self) -> List[str]:
        """
        获取所有有床位数据的科室列表

        Returns:
            科室名称列表
        """
        beds = self.load_beds()
        depts = set()
        for bed in beds:
            if bed.get("dept"):
                depts.add(bed["dept"])
        return sorted(list(depts))

    def get_bed_summary(self) -> Dict[str, Dict[str, Any]]:
        """
        获取床位汇总信息（复用适配器的汇总方法）

        Returns:
            各科室床位汇总
        """
        return self.bed_adapter.get_dept_summary()

    def get_upcoming_discharges(self, within_hours: int = 24) -> List[Dict[str, Any]]:
        """
        获取即将出院的记录

        Args:
            within_hours: 时间范围（小时）

        Returns:
            即将出院的记录列表
        """
        return self.discharge_adapter.get_upcoming_discharges(within_hours)

    def get_pending_transfers(self) -> List[Dict[str, Any]]:
        """
        获取待完成的转科记录

        Returns:
            待完成转科记录列表
        """
        return self.transfer_adapter.get_pending_transfers()

    def reload(self) -> None:
        """重新加载所有适配器（用于文件更新后刷新数据）"""
        self.bed_adapter = create_adapter("bed_status", self.data_dir)
        self.discharge_adapter = create_adapter("discharge", self.data_dir)
        self.transfer_adapter = create_adapter("transfer", self.data_dir)