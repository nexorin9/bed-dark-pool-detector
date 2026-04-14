"""数据适配器模块"""
from .base import BaseAdapter
from .bed_status_adapter import BedStatusAdapter
from .discharge_adapter import DischargeAdapter
from .transfer_adapter import TransferAdapter
from .adapter_factory import create_adapter, create_all_adapters
from .data_loader import DataLoader

__all__ = [
    "BaseAdapter",
    "BedStatusAdapter",
    "DischargeAdapter",
    "TransferAdapter",
    "create_adapter",
    "create_all_adapters",
    "DataLoader",
]