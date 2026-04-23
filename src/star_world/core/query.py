"""Query — 独立链式声明模块，描述 System 的数据访问依赖。"""

from dataclasses import dataclass, field

from .types import AccessMode


@dataclass
class QueryEntry:
    comp_type: type
    mode: AccessMode
    is_singleton: bool = False


class Query:
    """链式 Query 构造器，可单独使用或作为 System 类变量的静态依赖声明。"""

    def __init__(self) -> None:
        self._entries: list[QueryEntry] = []
        self._excludes: set[type] = set()

    # ---- 普通 Component ----

    def ro(self, *types: type) -> "Query":
        """声明只读访问若干 Component 类型。"""
        for t in types:
            self._entries.append(QueryEntry(t, AccessMode.READ_ONLY))
        return self

    def rw(self, *types: type) -> "Query":
        """声明读写访问若干 Component 类型。"""
        for t in types:
            self._entries.append(QueryEntry(t, AccessMode.READ_WRITE))
        return self

    # ---- SingletonComponent ----

    def ro_singleton(self, *types: type) -> "Query":
        """声明只读访问若干 SingletonComponent 类型。"""
        for t in types:
            self._entries.append(QueryEntry(t, AccessMode.READ_ONLY, is_singleton=True))
        return self

    def rw_singleton(self, *types: type) -> "Query":
        """声明读写访问若干 SingletonComponent 类型。"""
        for t in types:
            self._entries.append(
                QueryEntry(t, AccessMode.READ_WRITE, is_singleton=True)
            )
        return self

    # ---- 排除过滤 ----

    def exclude(self, *types: type) -> "Query":
        """排除含有指定 Component 的实体。"""
        self._excludes.update(types)
        return self

    # ---- 访问器（供调度器 / Context 使用）----

    @property
    def entries(self) -> list[QueryEntry]:
        return list(self._entries)

    @property
    def excludes(self) -> set[type]:
        return set(self._excludes)

    def required_components(self) -> set[type]:
        """非 singleton 的必要 Component 集合（用于过滤实体）。"""
        return {e.comp_type for e in self._entries if not e.is_singleton}

    def rw_components(self) -> set[type]:
        """读写 Component 集合（非 singleton）。"""
        return {
            e.comp_type
            for e in self._entries
            if not e.is_singleton and e.mode == AccessMode.READ_WRITE
        }

    def ro_components(self) -> set[type]:
        """只读 Component 集合（非 singleton）。"""
        return {
            e.comp_type
            for e in self._entries
            if not e.is_singleton and e.mode == AccessMode.READ_ONLY
        }

    def singleton_entries(self) -> list[QueryEntry]:
        """所有 singleton 访问记录。"""
        return [e for e in self._entries if e.is_singleton]
