"""EntityBuilder — 链式实体构造器。"""

from typing import TYPE_CHECKING

from .component import Component

if TYPE_CHECKING:
    from .types import Entity
    from .world import World


class EntityBuilder:
    """通过 world.spawn() 获得，链式添加 Component，最后 .build() 返回 Entity ID。"""

    def __init__(self, entity: "Entity", world: "World") -> None:
        self._entity = entity
        self._world = world

    def with_(self, *components: Component) -> "EntityBuilder":
        """添加一个或多个 Component。"""
        for comp in components:
            self._world.add_component(self._entity, comp)
        return self

    def tag(self, tag_type: type) -> "EntityBuilder":
        """添加 Tag Component（空 dataclass）。"""
        self._world.add_component(self._entity, tag_type())
        return self

    def build(self) -> "Entity":
        """完成构建，返回 Entity ID。"""
        return self._entity
