# star_world/core/__init__.py
from .component import Component, SingletonComponent
from .types import AccessMode, Entity
from .query import Query
from .builder import EntityBuilder
from .schedule import Schedule, STAGES
from .system import System, Context
from .world import World

__all__ = [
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
]
