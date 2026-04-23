"""Scene 抽象基类 和 SceneManager。"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .core.world import World


class Scene(ABC):
    """开发时组织单元：向 World 注册 Systems，创建并跟踪实体。"""

    scene_id: str = ""

    def __init__(self) -> None:
        self._entities: set[int] = set()

    @abstractmethod
    def on_enter(self, world: "World") -> None: ...

    def on_exit(self, world: "World") -> None:
        pass

    def on_pause(self, world: "World") -> None:
        pass

    def on_resume(self, world: "World") -> None:
        pass

    def track(self, entity: int) -> int:
        """记录本场景创建的实体，退出时自动销毁。"""
        self._entities.add(entity)
        return entity

    def cleanup(self, world: "World") -> None:
        """退出时：销毁所有实体 + 注销场景 Systems。"""
        for entity in self._entities:
            world.despawn(entity)
        self._entities.clear()
        world.remove_scene_systems(self.scene_id)


class SceneManager:
    """管理 Scene 注册、激活、切换和栈操作。由 App 持有。"""

    def __init__(self, world: "World") -> None:
        self._world = world
        self._registry: dict[str, type[Scene]] = {}
        self._active: dict[str, Scene] = {}
        self._stack: list[dict[str, Scene]] = []

    def register(self, scene_class: type[Scene]) -> None:
        self._registry[scene_class.scene_id] = scene_class

    def activate(self, scene_id: str) -> None:
        if scene_id in self._active:
            return
        if scene_id not in self._registry:
            raise KeyError(f"Scene {scene_id!r} not registered")
        scene = self._registry[scene_id]()
        scene.on_enter(self._world)
        self._active[scene_id] = scene

    def deactivate(self, scene_id: str) -> None:
        if scene_id not in self._active:
            return
        scene = self._active.pop(scene_id)
        scene.on_exit(self._world)
        scene.cleanup(self._world)

    def switch(self, scene_id: str) -> None:
        """关闭所有当前场景，激活指定场景。"""
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        self.activate(scene_id)

    def switch_multi(self, *scene_ids: str) -> None:
        """关闭所有当前场景，同时激活多个场景。"""
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        for sid in scene_ids:
            self.activate(sid)

    def push(self, scene_id: str) -> None:
        """压栈：暂停当前场景，叠加新场景（如暂停菜单）。"""
        self._stack.append(dict(self._active))
        for scene in self._active.values():
            scene.on_pause(self._world)
        self._active = {}
        self.activate(scene_id)

    def pop(self) -> None:
        """出栈：关闭当前，恢复上一层。"""
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        if self._stack:
            prev = self._stack.pop()
            self._active = prev
            for scene in self._active.values():
                scene.on_resume(self._world)

    @property
    def active_scenes(self) -> list[str]:
        return list(self._active.keys())
