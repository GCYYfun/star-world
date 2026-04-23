"""Entity 类型和 AccessMode 枚举。"""
from enum import Enum, auto

# Entity 是纯 int ID
Entity = int


class AccessMode(Enum):
    READ_ONLY = auto()
    READ_WRITE = auto()
