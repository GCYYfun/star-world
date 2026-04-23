"""runner.py — PygameRunner：基于 pygame 的实时主循环 Runner。

负责：
  1. 初始化 / 退出 pygame
  2. 创建窗口（读取 GameConfig）
  3. 将 pygame 原生事件翻译成 star_world 事件并推入 EventQueue
  4. 驱动 world.tick(dt) + App._handle_scene_request()
  5. flush RenderBuffer，执行渲染命令到 pygame.Surface
  6. 填充背景、翻转帧缓冲、限制帧率
"""

import time
from typing import TYPE_CHECKING

import pygame

from ...app import IRunner
from ...singletons import EventQueue, GameConfig, RenderBuffer
from .events import QuitEvent, pygame_event_to_star

if TYPE_CHECKING:
    from ...app import App


class PygameRunner(IRunner):
    """基于 pygame 的实时主循环 Runner。

    用法::

        from star_world.backends.pygame.runner import PygameRunner

        app.set_runner(PygameRunner())
        app.run()
    """

    def __init__(
        self,
        *,
        clear_color: tuple[int, int, int] = (0, 0, 0),
        max_dt: float = 0.05,
    ) -> None:
        """
        Args:
            clear_color: 每帧填充背景的 RGB 颜色，默认黑色。
            max_dt:      单帧最大 dt（秒），防止大卡顿时逻辑跳帧，默认 50ms。
        """

        self._clear_color = clear_color
        self._max_dt = max_dt
        self._running = False

        # 提前初始化 pygame，使得 Scene.on_enter 中可以安全使用字体、图像等
        pygame.init()

    # ------------------------------------------------------------------ #

    def stop(self) -> None:
        """外部请求停止主循环（也可由 QuitEvent 系统调用）。"""
        self._running = False

    # ------------------------------------------------------------------ #

    def run(self, app: "App") -> None:  # noqa: C901
        import pygame

        # ---- 读取配置 ----
        cfg: GameConfig = (
            app.world.get_singleton(GameConfig)
            if app.world.has_singleton(GameConfig)
            else GameConfig()
        )

        flags = 0
        screen: pygame.Surface = pygame.display.set_mode((cfg.width, cfg.height), flags)
        pygame.display.set_caption(cfg.title)
        clock = pygame.time.Clock()

        # ---- 获取 Singleton 引用（若已注册） ----
        eq: EventQueue | None = (
            app.world.get_singleton(EventQueue)
            if app.world.has_singleton(EventQueue)
            else None
        )
        render_buf: RenderBuffer | None = (
            app.world.get_singleton(RenderBuffer)
            if app.world.has_singleton(RenderBuffer)
            else None
        )

        last_time = time.perf_counter()
        self._running = True

        try:
            while self._running:
                # ---- 1. 计算 dt ----
                now = time.perf_counter()
                dt = min(now - last_time, self._max_dt)
                last_time = now

                # ---- 2. 采集输入，翻译为 star_world 事件 ----
                for raw_event in pygame.event.get():
                    if raw_event.type == pygame.QUIT:
                        self._running = False
                        if eq is not None:
                            eq.push(QuitEvent())
                        break

                    star_event = pygame_event_to_star(raw_event)
                    if star_event is not None and eq is not None:
                        eq.push(star_event)

                # ---- 3. ECS 一帧 ----
                app.world.tick(dt)

                # ---- 4. 场景切换 ----
                app._handle_scene_request()

                # ---- 5. 渲染 ----
                screen.fill(self._clear_color)

                if render_buf is not None:
                    for cmd in render_buf.flush():
                        # 渲染命令协议：对象需实现 execute(screen)
                        if hasattr(cmd, "execute"):
                            cmd.execute(screen)

                pygame.display.flip()

                # ---- 6. 限帧 ----
                clock.tick(cfg.fps)

        finally:
            pygame.quit()
