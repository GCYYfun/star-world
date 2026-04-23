"""System 抽象基类 和 Context 受约束访问器。"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Iterator, TypeVar

from .component import Component, SingletonComponent
from .query import Query
from .types import Entity

if TYPE_CHECKING:
    from .world import World

C = TypeVar("C", bound=Component)
S = TypeVar("S", bound=SingletonComponent)


class System(ABC):
    """无状态 System 基类。所有逻辑写在 update(ctx) 中。"""

    query: Query = Query()
    priority: int = 100

    @abstractmethod
    def update(self, ctx: "Context") -> None: ...

    def on_start(self, ctx: "Context") -> None:
        pass

    def on_stop(self, ctx: "Context") -> None:
        pass


class Context:
    """调度器为每个 System 创建，只暴露 query 声明范围内的数据。"""

    def __init__(self, world: "World", query: Query) -> None:
        self._world = world
        self._query = query

    # ---- 实体迭代 ----

    def iter(self, *types: type) -> Iterator[tuple[Entity, tuple]]:
        """迭代拥有所有指定 Component 类型的实体，自动排除 excludes。"""
        required = set(types)
        excludes = self._query.excludes
        yield from self._world._iter_entities(required, excludes, types)

    # ---- 单实体访问 ----

    def get(self, entity: Entity, comp_type: type[C]) -> C | None:
        return self._world.get_component(entity, comp_type)

    # ---- SingletonComponent 访问 ----

    def singleton(self, comp_type: type[S]) -> S:
        """只读访问（声明了 ro_singleton 的才允许）。"""
        return self._world.get_singleton(comp_type)

    def singleton_rw(self, comp_type: type[S]) -> S:
        """读写访问（声明了 rw_singleton 的才允许）。"""
        return self._world.get_singleton(comp_type)

    # ---- 实体生命周期 ----

    def spawn(self):
        return self._world.spawn()

    def despawn(self, entity: Entity) -> None:
        self._world.despawn(entity)

    # ---- 事件 ----

    def emit(self, event) -> None:
        """向 EventQueue singleton 推送事件。"""
        from ..singletons import EventQueue  # 延迟导入避免循环

        eq = self._world.get_singleton(EventQueue)
        eq.push(event)
