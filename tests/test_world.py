"""tests/test_world.py — World 核心功能测试。"""
import pytest
from dataclasses import dataclass

from star_world import (
    App, CoreModule, Component, SingletonComponent, World,
    Time, EventQueue, RenderBuffer, SceneRequest, GameConfig,
)


@dataclass
class Position(Component):
    x: float = 0.0
    y: float = 0.0


@dataclass
class Velocity(Component):
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class Tag(Component):
    pass


@dataclass
class MySingleton(SingletonComponent):
    value: int = 42


# ------------------------------------------------------------------ #
# Entity / Component
# ------------------------------------------------------------------ #

class TestEntityComponent:
    def test_spawn_and_add_component(self):
        world = World()
        entity = world.spawn().with_(Position(1, 2)).build()
        pos = world.get_component(entity, Position)
        assert pos is not None
        assert pos.x == 1.0 and pos.y == 2.0

    def test_multiple_components(self):
        world = World()
        entity = world.spawn().with_(Position(3, 4), Velocity(1, 2)).build()
        assert world.get_component(entity, Position) is not None
        assert world.get_component(entity, Velocity) is not None

    def test_tag(self):
        world = World()
        entity = world.spawn().tag(Tag).build()
        assert world.has_component(entity, Tag)

    def test_get_missing_component_returns_none(self):
        world = World()
        entity = world.spawn().build()
        assert world.get_component(entity, Position) is None

    def test_remove_component(self):
        world = World()
        entity = world.spawn().with_(Position()).build()
        assert world.remove_component(entity, Position)
        assert world.get_component(entity, Position) is None

    def test_despawn(self):
        world = World()
        entity = world.spawn().with_(Position()).build()
        world.despawn(entity)
        # 帧末清理，直接触发
        world._destroy(entity)
        assert world.get_component(entity, Position) is None


# ------------------------------------------------------------------ #
# SingletonComponent
# ------------------------------------------------------------------ #

class TestSingletonComponent:
    def test_add_and_get_singleton(self):
        world = World()
        world.add_singleton(MySingleton(value=99))
        s = world.get_singleton(MySingleton)
        assert s.value == 99

    def test_singleton_duplicate_raises(self):
        world = World()
        world.add_singleton(MySingleton())
        with pytest.raises(ValueError):
            world.add_singleton(MySingleton())

    def test_singleton_missing_raises(self):
        world = World()
        with pytest.raises(KeyError):
            world.get_singleton(MySingleton)

    def test_has_singleton(self):
        world = World()
        assert not world.has_singleton(MySingleton)
        world.add_singleton(MySingleton())
        assert world.has_singleton(MySingleton)


# ------------------------------------------------------------------ #
# World.tick
# ------------------------------------------------------------------ #

class TestWorldTick:
    def _make_world(self):
        world = World()
        world.add_singleton(Time())
        world.add_singleton(EventQueue())
        world.add_singleton(RenderBuffer())
        world.add_singleton(SceneRequest())
        world.add_singleton(GameConfig())
        return world

    def test_tick_updates_time(self):
        world = self._make_world()
        world.tick(0.016)
        t = world.get_singleton(Time)
        assert t.frame == 1
        assert abs(t.delta - 0.016) < 1e-9
        assert abs(t.elapsed_real - 0.016) < 1e-9

    def test_tick_clears_events(self):
        world = self._make_world()
        world.get_singleton(EventQueue).push("evt")
        world.tick(0.016)
        assert world.get_singleton(EventQueue).drain() == []

    def test_despawn_processed_at_frame_end(self):
        world = self._make_world()
        entity = world.spawn().with_(Position()).build()
        world.despawn(entity)
        assert world.get_component(entity, Position) is not None  # 还未清理
        world.tick(0.0)
        assert world.get_component(entity, Position) is None
