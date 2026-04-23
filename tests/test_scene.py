"""tests/test_scene.py — Scene + SceneManager 集成测试。"""
from dataclasses import dataclass

from star_world import (
    Component, System, Context, Query, World, Scene, SceneManager,
    App, CoreModule,
)
from star_world.backends.headless.runner import HeadlessRunner


@dataclass
class Marker(Component):
    label: str = ""


class SceneA(Scene):
    scene_id = "scene_a"
    entered = False
    exited = False

    def on_enter(self, world: World) -> None:
        SceneA.entered = True
        self._track(world.spawn().with_(Marker("a")).build())

    def on_exit(self, world: World) -> None:
        SceneA.exited = True


class SceneB(Scene):
    scene_id = "scene_b"
    entered = False

    def on_enter(self, world: World) -> None:
        SceneB.entered = True
        self._track(world.spawn().with_(Marker("b")).build())


class TestSceneManager:
    def _make_manager(self):
        world = World()
        mgr = SceneManager(world)
        mgr.register(SceneA)
        mgr.register(SceneB)
        # 重置类状态
        SceneA.entered = SceneA.exited = False
        SceneB.entered = False
        return world, mgr

    def test_activate_creates_entities(self):
        world, mgr = self._make_manager()
        mgr.activate("scene_a")
        assert SceneA.entered
        # Marker 实体存在（通过 comp_index）
        from star_world.core.world import World as W
        assert len(world._comp_index[Marker]) == 1

    def test_deactivate_destroys_entities(self):
        world, mgr = self._make_manager()
        mgr.activate("scene_a")
        mgr.deactivate("scene_a")
        assert SceneA.exited
        # 帧末才销毁，但标记已入队
        assert len(world._pending_despawn) > 0

    def test_switch_changes_active_scene(self):
        world, mgr = self._make_manager()
        mgr.activate("scene_a")
        mgr.switch("scene_b")
        assert SceneA.exited
        assert SceneB.entered
        assert mgr.active_scenes == ["scene_b"]

    def test_push_and_pop(self):
        world, mgr = self._make_manager()
        mgr.activate("scene_a")
        mgr.push("scene_b")
        assert "scene_b" in mgr.active_scenes
        assert "scene_a" not in mgr.active_scenes
        mgr.pop()
        assert "scene_a" in mgr.active_scenes


class TestAppHeadless:
    def test_headless_runs_frames(self):
        from star_world import Time

        counter = {"frames": 0}

        class CountSystem(System):
            query = Query().ro_singleton(Time)

            def update(self, ctx: Context) -> None:
                counter["frames"] += 1

        runner = HeadlessRunner(max_frames=10)
        app = (
            App()
            .add_module(CoreModule())
            .add_system(CountSystem(), stage="Update")
            .set_runner(runner)
        )
        app.run()
        assert counter["frames"] == 10
