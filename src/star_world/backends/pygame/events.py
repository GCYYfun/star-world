"""events.py — pygame 原生事件 → star_world 事件数据类的转换层。

star_world 的 ECS 系统不直接依赖 pygame，所有输入以纯 Python 数据类
传入 EventQueue，保持核心无依赖。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pygame as _pygame


# ------------------------------------------------------------------ #
# 键盘事件
# ------------------------------------------------------------------ #


@dataclass
class KeyDownEvent:
    """按键按下。"""

    key: int          # pygame.K_* 常量
    mod: int          # pygame.KMOD_* 修饰键掩码
    unicode: str = ""


@dataclass
class KeyUpEvent:
    """按键松开。"""

    key: int
    mod: int


# ------------------------------------------------------------------ #
# 鼠标事件
# ------------------------------------------------------------------ #


@dataclass
class MouseMotionEvent:
    """鼠标移动。"""

    x: float
    y: float
    dx: float
    dy: float
    buttons: tuple[int, int, int] = (0, 0, 0)  # (left, middle, right)


@dataclass
class MouseButtonDownEvent:
    """鼠标按钮按下。"""

    x: float
    y: float
    button: int   # 1=左键, 2=中键, 3=右键


@dataclass
class MouseButtonUpEvent:
    """鼠标按钮松开。"""

    x: float
    y: float
    button: int


@dataclass
class MouseWheelEvent:
    """鼠标滚轮。"""

    x: float   # 水平滚动（pygame 2.x）
    y: float   # 垂直滚动（正=向上）


# ------------------------------------------------------------------ #
# 窗口 / 系统事件
# ------------------------------------------------------------------ #


@dataclass
class QuitEvent:
    """用户关闭窗口。"""


@dataclass
class WindowResizedEvent:
    """窗口大小改变。"""

    width: int
    height: int


@dataclass
class WindowFocusGainedEvent:
    """窗口获得焦点。"""


@dataclass
class WindowFocusLostEvent:
    """窗口失去焦点。"""


# ------------------------------------------------------------------ #
# 手柄事件（可选，pygame 支持时有效）
# ------------------------------------------------------------------ #


@dataclass
class JoyButtonDownEvent:
    joy: int
    button: int


@dataclass
class JoyButtonUpEvent:
    joy: int
    button: int


@dataclass
class JoyAxisMotionEvent:
    joy: int
    axis: int
    value: float


# ------------------------------------------------------------------ #
# 转换入口
# ------------------------------------------------------------------ #


def pygame_event_to_star(event: "_pygame.event.Event") -> object | None:
    """将 pygame.event.Event 转换为 star_world 事件数据类。

    返回 None 表示该事件无需转发到 EventQueue（例如暂不支持的事件类型）。
    """
    import pygame

    match event.type:
        # --- 键盘 ---
        case pygame.KEYDOWN:
            return KeyDownEvent(
                key=event.key,
                mod=event.mod,
                unicode=getattr(event, "unicode", ""),
            )
        case pygame.KEYUP:
            return KeyUpEvent(key=event.key, mod=event.mod)

        # --- 鼠标 ---
        case pygame.MOUSEMOTION:
            return MouseMotionEvent(
                x=float(event.pos[0]),
                y=float(event.pos[1]),
                dx=float(event.rel[0]),
                dy=float(event.rel[1]),
                buttons=tuple(event.buttons),  # type: ignore[arg-type]
            )
        case pygame.MOUSEBUTTONDOWN:
            return MouseButtonDownEvent(
                x=float(event.pos[0]),
                y=float(event.pos[1]),
                button=event.button,
            )
        case pygame.MOUSEBUTTONUP:
            return MouseButtonUpEvent(
                x=float(event.pos[0]),
                y=float(event.pos[1]),
                button=event.button,
            )
        case pygame.MOUSEWHEEL:
            return MouseWheelEvent(
                x=float(getattr(event, "x", 0)),
                y=float(getattr(event, "y", 0)),
            )

        # --- 窗口 ---
        case pygame.QUIT:
            return QuitEvent()
        case pygame.VIDEORESIZE:
            return WindowResizedEvent(width=event.w, height=event.h)
        case pygame.ACTIVEEVENT:
            if hasattr(event, "gain"):
                if event.gain:
                    return WindowFocusGainedEvent()
                else:
                    return WindowFocusLostEvent()

        # --- 手柄 ---
        case pygame.JOYBUTTONDOWN:
            return JoyButtonDownEvent(joy=event.joy, button=event.button)
        case pygame.JOYBUTTONUP:
            return JoyButtonUpEvent(joy=event.joy, button=event.button)
        case pygame.JOYAXISMOTION:
            return JoyAxisMotionEvent(
                joy=event.joy, axis=event.axis, value=float(event.value)
            )

        case _:
            return None
