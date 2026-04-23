"""tests/test_system.py — System + Context 集成测试。"""
from dataclasses import dataclass

from star_world import (
    Component, System, Context, Query, World,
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
class Dead(Component):
    pass


def _make_world() -> World:
    world = World()
    world.add_singleton(Time())
    world.add_singleton(EventQueue())
    world.add_singleton(RenderBuffer())
    world.add_singleton(SceneRequest())
    world.add_singleton(GameConfig())
    return world


class MovementSystem(System):
    query = (
        Query()
        .rw(Position)
        .ro(Velocity)
        .ro_singleton(Time)
        .exclude(Dead)
    )
    priority = 10

    def update(self, ctx: Context) -> None:
        dt = ctx.singleton(Time).delta_scaled
        for _entity, (pos, vel) in ctx.iter(Position, Velocity):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt


class CollectorSystem(System):
    """收集所有迭代到的实体，用于断言。"""
    query = Query().ro(Position)
    collected: list = []

    def update(self, ctx: Context) -> None:
        CollectorSystem.collected.clear()
        for entity, (pos,) in ctx.iter(Position):
            CollectorSystem.collected.append(entity)


class TestSystem:
    def test_movement_system_updates_position(self):
        world = _make_world()
        world.add_system(MovementSystem(), stage="Update")
        entity = world.spawn().with_(Position(0, 0), Velocity(10, 5)).build()
        world.tick(0.1)
        pos = world.get_component(entity, Position)
        assert abs(pos.x - 1.0) < 1e-6
        assert abs(pos.y - 0.5) < 1e-6

    def test_exclude_filter(self):
        world = _make_world()
        world.add_system(MovementSystem(), stage="Update")
        # 带 Dead 标签的实体不应被更新
        dead_entity = world.spawn().with_(Position(0, 0), Velocity(10, 5), Dead()).build()
        alive_entity = world.spawn().with_(Position(0, 0), Velocity(10, 5)).build()
        world.tick(0.1)
        dead_pos = world.get_component(dead_entity, Position)
        alive_pos = world.get_component(alive_entity, Position)
        assert abs(dead_pos.x) < 1e-9   # 未移动
        assert abs(alive_pos.x - 1.0) < 1e-6

    def test_context_spawn_and_despawn(self):
        world = _make_world()

        class SpawnSystem(System):
            query = Query()
            did_run = False

            def update(self, ctx: Context) -> None:
                e = ctx.spawn().with_(Position(99, 99)).build()
                ctx.despawn(e)
                SpawnSystem.did_run = True

        world.add_system(SpawnSystem(), stage="Update")
        world.tick(0.0)
        assert SpawnSystem.did_run

    def test_singleton_access(self):
        world = _make_world()

        class CheckTime(System):
            query = Query().ro_singleton(Time)
            frame_seen = -1

            def update(self, ctx: Context) -> None:
                CheckTime.frame_seen = ctx.singleton(Time).frame

        world.add_system(CheckTime(), stage="Update")
        world.tick(0.016)  # frame 变为 1
        assert CheckTime.frame_seen == 1
