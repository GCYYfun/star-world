"""App 顶级入口、Module 功能打包单元、IRunner 接口。"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .core.world import World
from .scene import Scene, SceneManager
from .singletons import (
    EventQueue,
    GameConfig,
    RenderBuffer,
    SceneRequest,
    Time,
)

if TYPE_CHECKING:
    from .core.system import System


class IRunner(ABC):
    """Runner 接口 — 驱动主循环。"""

    @abstractmethod
    def run(self, app: "App") -> None: ...


class Module(ABC):
    """功能打包单元，通过 setup(app) 向 App 注册资源和系统。"""

    @abstractmethod
    def setup(self, app: "App") -> None: ...


class App:
    """顶级入口：持有唯一 World + SceneManager，驱动主循环。"""

    def __init__(self) -> None:
        self.world = World()
        self.scene_manager = SceneManager(self.world)
        self._runner: IRunner | None = None

    # ---- 链式配置 ----

    def add_module(self, module: Module) -> "App":
        module.setup(self)
        return self

    def add_system(self, system: "System", stage: str = "Update") -> "App":
        self.world.add_system(system, stage)
        return self

    def set_runner(self, runner: IRunner) -> "App":
        self._runner = runner
        return self

    # ---- 场景管理（便捷方法）----

    def register_scene(self, scene_class: type[Scene]) -> "App":
        self.scene_manager.register(scene_class)
        return self

    # ---- 场景切换请求处理（由 Runner 在每帧 tick 后调用）----

    def _handle_scene_request(self) -> None:
        if not self.world.has_singleton(SceneRequest):
            return
        req = self.world.get_singleton(SceneRequest)
        if not req.action:
            return
        match req.action:
            case "switch":
                self.scene_manager.switch(req.scene_id)
            case "switch_multi":
                self.scene_manager.switch_multi(req.scene_id, *req.extra)
            case "push":
                self.scene_manager.push(req.scene_id)
            case "pop":
                self.scene_manager.pop()
        req.clear()

    def run(self) -> None:
        if self._runner is None:
            raise RuntimeError(
                "No runner set. Call app.set_runner(...) or add a runner module."
            )
        self._runner.run(self)


# ---- 内置 Module ----


class CoreModule(Module):
    """注册核心 Singleton：Time, EventQueue, RenderBuffer, SceneRequest, GameConfig。"""

    def __init__(self, config: GameConfig | None = None) -> None:
        self._config = config or GameConfig()

    def setup(self, app: App) -> None:
        app.world.add_singleton(Time())
        app.world.add_singleton(EventQueue())
        app.world.add_singleton(RenderBuffer())
        app.world.add_singleton(SceneRequest())
        app.world.add_singleton(self._config)
