"""star_world — 现代 Python ECS 框架公共 API。"""
from .core.component import Component, SingletonComponent
from .core.types import AccessMode, Entity
from .core.query import Query
from .core.builder import EntityBuilder
from .core.schedule import Schedule, STAGES
from .core.system import System, Context
from .core.world import World

from .singletons import (
    EventQueue,
    GameConfig,
    RenderBuffer,
    SceneRequest,
    Time,
)

from .scene import Scene, SceneManager
from .app import App, CoreModule, IRunner, Module

__all__ = [
    # core primitives
    "Entity",
    "AccessMode",
    "Component",
    "SingletonComponent",
    "Query",
    "EntityBuilder",
    "Schedule",
    "STAGES",
    "System",
    "Context",
    "World",
    # built-in singletons
    "Time",
    "RenderBuffer",
    "EventQueue",
    "SceneRequest",
    "GameConfig",
    # scene layer
    "Scene",
    "SceneManager",
    # app layer
    "App",
    "Module",
    "CoreModule",
    "IRunner",
]
