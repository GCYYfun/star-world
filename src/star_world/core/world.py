"""World — ECS 核心容器。"""

from collections import defaultdict
from typing import Iterator, TypeVar

from .builder import EntityBuilder
from .component import Component, SingletonComponent
from .query import Query
from .schedule import Schedule
from .types import Entity

C = TypeVar("C", bound=Component)
S = TypeVar("S", bound=SingletonComponent)


class World:
    """管理 Entity / Component / SingletonComponent / System / Schedule 的核心类。"""

    def __init__(self) -> None:
        # entity -> {comp_type -> comp_instance}
        self._entities: dict[Entity, dict[type, Component]] = {}
        # comp_type -> set of entities having that component
        self._comp_index: defaultdict[type, set[Entity]] = defaultdict(set)
        # singleton comp_type -> entity id
        self._singleton_index: dict[type, Entity] = {}
        self._entity_counter: int = 0
        self._schedule: Schedule = Schedule()
        self._pending_despawn: set[Entity] = set()

    # ------------------------------------------------------------------ #
    # Entity
    # ------------------------------------------------------------------ #

    def spawn(self) -> EntityBuilder:
        """分配新 Entity，返回 EntityBuilder 链式添加 Component。"""
        self._entity_counter += 1
        entity = self._entity_counter
        self._entities[entity] = {}
        return EntityBuilder(entity, self)

    def despawn(self, entity: Entity) -> None:
        """将 Entity 加入帧末销毁队列。"""
        self._pending_despawn.add(entity)

    def despawn_by_scene(self, entities: set[Entity]) -> None:
        """批量标记销毁（Scene 退出时使用）。"""
        self._pending_despawn.update(entities)

    def _destroy(self, entity: Entity) -> None:
        """立即销毁 Entity 及其所有 Component。"""
        if entity not in self._entities:
            return
        for comp_type in list(self._entities[entity].keys()):
            self._comp_index[comp_type].discard(entity)
        del self._entities[entity]

    # ------------------------------------------------------------------ #
    # Component
    # ------------------------------------------------------------------ #

    def add_component(self, entity: Entity, comp: Component) -> None:
        if entity not in self._entities:
            raise KeyError(f"Entity {entity} does not exist")
        comp_type = type(comp)
        self._entities[entity][comp_type] = comp
        self._comp_index[comp_type].add(entity)

    def get_component(self, entity: Entity, comp_type: type[C]) -> C | None:
        comps = self._entities.get(entity)
        if comps is None:
            return None
        return comps.get(comp_type)  # type: ignore[return-value]

    def remove_component(self, entity: Entity, comp_type: type) -> bool:
        comps = self._entities.get(entity)
        if comps is None or comp_type not in comps:
            return False
        del comps[comp_type]
        self._comp_index[comp_type].discard(entity)
        return True

    def has_component(self, entity: Entity, comp_type: type) -> bool:
        comps = self._entities.get(entity)
        return comps is not None and comp_type in comps

    # ------------------------------------------------------------------ #
    # SingletonComponent
    # ------------------------------------------------------------------ #

    def add_singleton(self, comp: SingletonComponent) -> Entity:
        """注册 SingletonComponent，每种类型只能注册一次。"""
        comp_type = type(comp)
        if comp_type in self._singleton_index:
            raise ValueError(f"Singleton {comp_type.__name__!r} already registered")
        # 分配专属 Entity
        self._entity_counter += 1
        entity = self._entity_counter
        self._entities[entity] = {comp_type: comp}
        self._comp_index[comp_type].add(entity)
        self._singleton_index[comp_type] = entity
        return entity

    def get_singleton(self, comp_type: type[S]) -> S:
        entity = self._singleton_index.get(comp_type)
        if entity is None:
            raise KeyError(f"Singleton {comp_type.__name__!r} not registered")
        return self._entities[entity][comp_type]  # type: ignore[return-value]

    def has_singleton(self, comp_type: type) -> bool:
        return comp_type in self._singleton_index

    # ------------------------------------------------------------------ #
    # System / Schedule
    # ------------------------------------------------------------------ #

    def add_system(self, system, stage: str = "Update", scene_id: str = "") -> None:
        self._schedule.add_system(system, stage, scene_id)

    def remove_scene_systems(self, scene_id: str) -> None:
        self._schedule.remove_scene_systems(scene_id)

    # ------------------------------------------------------------------ #
    # Tick（主循环一帧）
    # ------------------------------------------------------------------ #

    def tick(self, dt: float) -> None:
        """执行一帧：更新 Time → Schedule → 清理销毁队列 → 清理事件。"""
        # 更新 Time singleton（若已注册）
        if self.has_singleton(_get_time_type()):
            t = self.get_singleton(_get_time_type())
            t.delta = dt
            t.elapsed_real += dt
            t.elapsed += dt * t.scale
            t.frame += 1

        self._schedule.run(self)

        # 帧末销毁
        for e in self._pending_despawn:
            self._destroy(e)
        self._pending_despawn.clear()

        # 帧末清空事件队列（若已注册）
        if self.has_singleton(_get_event_queue_type()):
            self.get_singleton(_get_event_queue_type()).clear()

    # ------------------------------------------------------------------ #
    # 内部迭代（供 Context 调用）
    # ------------------------------------------------------------------ #

    def _iter_entities(
        self,
        required: set[type],
        excludes: set[type],
        ordered_types: tuple[type, ...],
    ) -> Iterator[tuple[Entity, tuple]]:
        """返回同时拥有所有 required 类型、且不含 excludes 类型的实体。"""
        if not required:
            return

        # 取拥有第一个类型的实体集，再逐步与其他集合求交
        candidate_sets = [self._comp_index[t] for t in required]
        # 从最小集开始，减少遍历量
        smallest = min(candidate_sets, key=len)
        candidates = set(smallest)
        for s in candidate_sets:
            if s is not smallest:
                candidates &= s

        # 排除
        for ex_type in excludes:
            candidates -= self._comp_index[ex_type]

        for entity in candidates:
            comps = self._entities.get(entity)
            if comps is None:
                continue
            yield entity, tuple(comps[t] for t in ordered_types)


def _get_time_type():
    from ..singletons import Time

    return Time


def _get_event_queue_type():
    from ..singletons import EventQueue

    return EventQueue
