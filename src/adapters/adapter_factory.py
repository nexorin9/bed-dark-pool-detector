"""适配器工厂模块"""
import os
from typing import Literal
from .base import BaseAdapter
from .bed_status_adapter import BedStatusAdapter
from .discharge_adapter import DischargeAdapter
from .transfer_adapter import TransferAdapter


def create_adapter(
    adapter_type: Literal["bed_status", "discharge", "transfer"],
    data_dir: str = None,
) -> BaseAdapter:
    """
    根据类型创建对应的适配器实例

    Args:
        adapter_type: 适配器类型
            - "bed_status": 床位状态适配器
            - "discharge": 出院记录适配器
            - "transfer": 转科记录适配器
        data_dir: 数据目录路径，默认为项目根目录下的 data/

    Returns:
        对应的适配器实例

    Raises:
        ValueError: 当 adapter_type 不合法时
    """
    if data_dir is None:
        # 默认使用项目根目录下的 data/
        data_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data"
        )

    adapter_map = {
        "bed_status": (BedStatusAdapter, "beds.csv"),
        "discharge": (DischargeAdapter, "discharges.csv"),
        "transfer": (TransferAdapter, "transfers.csv"),
    }

    if adapter_type not in adapter_map:
        raise ValueError(
            f"Unknown adapter type: {adapter_type}. "
            f"Valid types are: {list(adapter_map.keys())}"
        )

    adapter_class, filename = adapter_map[adapter_type]
    data_source = os.path.join(data_dir, filename)

    return adapter_class(data_source)


def create_all_adapters(data_dir: str = None) -> dict[str, BaseAdapter]:
    """
    创建所有三种适配器

    Args:
        data_dir: 数据目录路径

    Returns:
        包含三种适配器的字典
    """
    return {
        "bed_status": create_adapter("bed_status", data_dir),
        "discharge": create_adapter("discharge", data_dir),
        "transfer": create_adapter("transfer", data_dir),
    }