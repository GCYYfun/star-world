# star_world/backends/pygame/__init__.py
"""pygame backend — PygameRunner, PygameModule 及所有输入事件数据类。"""

from .events import (
    JoyAxisMotionEvent,
    JoyButtonDownEvent,
    JoyButtonUpEvent,
    KeyDownEvent,
    KeyUpEvent,
    MouseButtonDownEvent,
    MouseButtonUpEvent,
    MouseMotionEvent,
    MouseWheelEvent,
    QuitEvent,
    WindowFocusGainedEvent,
    WindowFocusLostEvent,
    WindowResizedEvent,
    pygame_event_to_star,
)
from .module import PygameModule, PygameQuitSystem
from .runner import PygameRunner

__all__ = [
    # runner & module
    "PygameRunner",
    "PygameModule",
    "PygameQuitSystem",
    # events
    "pygame_event_to_star",
    "QuitEvent",
    "KeyDownEvent",
    "KeyUpEvent",
    "MouseMotionEvent",
    "MouseButtonDownEvent",
    "MouseButtonUpEvent",
    "MouseWheelEvent",
    "WindowResizedEvent",
    "WindowFocusGainedEvent",
    "WindowFocusLostEvent",
    "JoyButtonDownEvent",
    "JoyButtonUpEvent",
    "JoyAxisMotionEvent",
]
