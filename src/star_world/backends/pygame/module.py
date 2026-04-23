"""module.py — PygameModule：一步注册 pygame 后端所需的 Runner 和输入系统。

用法::

    from star_world import App, CoreModule, GameConfig
    from star_world.backends.pygame.module import PygameModule

    app = (
        App()
        .add_module(CoreModule(GameConfig(title="My Game", width=1280, height=720)))
        .add_module(PygameModule())
    )
    app.run()
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...app import Module
from ...core.query import Query
from ...core.system import Context, System
from ...singletons import EventQueue, SceneRequest
from .events import KeyDownEvent, QuitEvent
from .runner import PygameRunner

if TYPE_CHECKING:
    import pygame as _pygame

    from ...app import App


# ------------------------------------------------------------------ #
# 内置输入系统
# ------------------------------------------------------------------ #


class PygameQuitSystem(System):
    """监听 QuitEvent，自动停止 Runner（支持 ESC 退出，可选）。

    若已注册，接收到 QuitEvent 时将 runner.stop() 的逻辑留给 Runner 自身；
    此系统仅作为 ECS 层的示例/扩展点，让用户可以在 System 内响应退出。
    """

    query = Query().ro_singleton(EventQueue)
    priority = 1  # 优先处理退出

    def __init__(self, esc_to_quit: bool = False) -> None:
        self._esc_to_quit = esc_to_quit

    def update(self, ctx: Context) -> None:
        import pygame

        eq = ctx.singleton(EventQueue)

        # 窗口关闭事件
        if eq.drain_type(QuitEvent):
            # Runner 已在事件采集阶段捕获 QUIT 并设置 _running=False；
            # 此处可做额外清理（如保存存档）。
            pass

        # ESC 退出（可选）
        if self._esc_to_quit:
            for e in eq.drain_type(KeyDownEvent):
                if e.key == pygame.K_ESCAPE:
                    # 通过 SceneRequest pop 或直接通知 runner
                    break


# ------------------------------------------------------------------ #
# PygameModule
# ------------------------------------------------------------------ #


class PygameModule(Module):
    """一步注册 pygame 后端。

    会自动：
      - 创建并设置 PygameRunner
      - 注册 PygameQuitSystem（PreUpdate 阶段）

    Args:
        clear_color:  每帧背景填充色，默认 (0, 0, 0)。
        max_dt:       最大 dt 上限（秒），防止大卡顿时逻辑跳帧，默认 0.05。
        esc_to_quit:  是否允许 ESC 键退出，默认 False。
    """

    def __init__(
        self,
        *,
        clear_color: tuple[int, int, int] = (0, 0, 0),
        max_dt: float = 0.05,
        esc_to_quit: bool = False,
    ) -> None:
        self._runner = PygameRunner(clear_color=clear_color, max_dt=max_dt)
        self._esc_to_quit = esc_to_quit

    # 供外部访问 runner（如提前调用 runner.stop()）
    @property
    def runner(self) -> PygameRunner:
        return self._runner

    def setup(self, app: "App") -> None:
        app.set_runner(self._runner)
        app.world.add_system(
            PygameQuitSystem(esc_to_quit=self._esc_to_quit),
            stage="PreUpdate",
        )
