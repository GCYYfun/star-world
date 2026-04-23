"""HeadlessRunner — 无渲染运行，用于 CI / 测试 / 仿真。"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ...app import IRunner
from ...singletons import GameConfig

if TYPE_CHECKING:
    from ...app import App


class HeadlessRunner(IRunner):
    """以固定步长运行指定帧数后退出，不依赖任何图形库。"""

    def __init__(self, max_frames: int = 0, fps: int = 60) -> None:
        self._max_frames = max_frames  # 0 表示无限循环
        self._fps = fps
        self._running = False

    def stop(self) -> None:
        self._running = False

    def run(self, app: "App") -> None:

        cfg = (
            app.world.get_singleton(GameConfig)
            if app.world.has_singleton(GameConfig)
            else None
        )
        fps = cfg.fps if cfg else self._fps
        dt = 1.0 / fps

        self._running = True
        frame = 0
        while self._running:
            if self._max_frames > 0 and frame >= self._max_frames:
                break

            app.world.tick(dt)
            app._handle_scene_request()

            frame += 1
