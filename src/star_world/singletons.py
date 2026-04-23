"""内置 SingletonComponent：Time, RenderBuffer, EventQueue, SceneRequest, GameConfig。"""

from dataclasses import dataclass, field

from .core.component import SingletonComponent


@dataclass
class Time(SingletonComponent):
    """帧时间信息。"""

    delta: float = 0.0  # 本帧时间差（秒，未缩放）
    elapsed: float = 0.0  # 逻辑时间（受 scale 影响）
    elapsed_real: float = 0.0  # 真实累计时间
    scale: float = 1.0  # 0=暂停, 0.5=慢动作, 2=快进
    frame: int = 0

    @property
    def delta_scaled(self) -> float:
        return self.delta * self.scale


@dataclass
class RenderBuffer(SingletonComponent):
    """渲染命令缓冲 — System 写入，Runner 每帧 flush。"""

    _commands: list = field(default_factory=list, repr=False)

    def push(self, cmd) -> None:
        self._commands.append(cmd)

    def flush(self) -> list:
        cmds = list(self._commands)
        self._commands.clear()
        return cmds


@dataclass
class EventQueue(SingletonComponent):
    """帧内事件队列 — 帧末自动清空。"""

    _events: list = field(default_factory=list, repr=False)

    def push(self, event) -> None:
        self._events.append(event)

    def drain(self) -> list:
        return list(self._events)

    def drain_type(self, event_type: type) -> list:
        return [e for e in self._events if isinstance(e, event_type)]

    def clear(self) -> None:
        self._events.clear()


@dataclass
class SceneRequest(SingletonComponent):
    """System 请求场景切换的纯数据桥梁。"""

    action: str = ""  # "switch" | "switch_multi" | "push" | "pop"
    scene_id: str = ""
    extra: list = field(default_factory=list)

    def clear(self) -> None:
        self.action = ""
        self.scene_id = ""
        self.extra.clear()


@dataclass
class GameConfig(SingletonComponent):
    """游戏全局配置。"""

    width: int = 1280
    height: int = 720
    fps: int = 60
    title: str = "star_world Game"
    headless: bool = False
