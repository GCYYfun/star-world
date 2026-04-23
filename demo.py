"""
demo.py — star_world ECS 框架演示

场景：太空射击游戏核心逻辑（纯 headless，无渲染）

流程：
  MenuScene (主菜单) → GameScene (游戏) → 敌人死亡后切回 MenuScene

包含：
  - 多 Component（Position, Velocity, Health, Player, Enemy, Bullet, Dead）
  - 多 System（MovementSystem, BulletSystem, DamageSystem, DeathSystem, AiSystem）
  - SingletonComponent（Time, EventQueue, SceneRequest, GameConfig）
  - EventQueue 事件通信（DamageEvent）
  - Scene 切换（switch_multi → push/pop）
  - HeadlessRunner 驱动
"""

from dataclasses import dataclass, field

from star_world import (
    App,
    CoreModule,
    Component,
    System,
    Context,
    Query,
    Scene,
    World,
    Time,
    EventQueue,
    SceneRequest,
    GameConfig,
)
from star_world.backends.headless.runner import HeadlessRunner


# ================================================================== #
# Components
# ================================================================== #


@dataclass
class Position(Component):
    x: float = 0.0
    y: float = 0.0


@dataclass
class Velocity(Component):
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class Health(Component):
    current: int = 100
    maximum: int = 100

    @property
    def is_dead(self) -> bool:
        return self.current <= 0


@dataclass
class Player(Component):
    pass


@dataclass
class Enemy(Component):
    name: str = "Enemy"


@dataclass
class Bullet(Component):
    owner: int = 0  # 发射者 Entity
    damage: int = 25


@dataclass
class Dead(Component):
    pass


# ================================================================== #
# Events
# ================================================================== #


@dataclass
class DamageEvent:
    target: int
    amount: int
    source: str = ""


@dataclass
class LogEvent:
    message: str


# ================================================================== #
# Systems
# ================================================================== #


class MovementSystem(System):
    """更新所有有速度的活体位置。"""

    query = Query().rw(Position).ro(Velocity).ro_singleton(Time).exclude(Dead)
    priority = 10

    def update(self, ctx: Context) -> None:
        dt = ctx.singleton(Time).delta_scaled
        for _e, (pos, vel) in ctx.iter(Position, Velocity):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt


class AiSystem(System):
    """简单 AI：敌人每帧向玩家方向靠近（匀速）。"""

    query = Query().ro(Position, Enemy, Player).rw(Velocity).exclude(Dead)
    priority = 20

    def update(self, ctx: Context) -> None:
        # 找玩家位置
        player_pos = None
        for _e, (pos,) in ctx.iter(Position):
            if ctx.get(_e, Player) is not None:
                player_pos = pos
                break

        if player_pos is None:
            return

        speed = 60.0
        for _e, (pos, _enemy, vel) in ctx.iter(Position, Enemy, Velocity):
            dx = player_pos.x - pos.x
            dy = player_pos.y - pos.y
            dist = (dx**2 + dy**2) ** 0.5
            if dist > 0.1:
                vel.vx = dx / dist * speed
                vel.vy = dy / dist * speed


class BulletSystem(System):
    """检测子弹与敌人的碰撞，发出 DamageEvent，然后销毁子弹。"""

    query = Query().ro(Position, Bullet).exclude(Dead)
    priority = 30

    HIT_RADIUS = 15.0

    def update(self, ctx: Context) -> None:
        # 收集敌人位置
        enemies: list[tuple[int, Position]] = []
        for e, (pos,) in ctx.iter(Position):
            if ctx.get(e, Enemy) is not None and ctx.get(e, Dead) is None:
                enemies.append((e, pos))

        to_despawn = []
        for bullet_e, (bpos, bullet) in ctx.iter(Position, Bullet):
            for enemy_e, epos in enemies:
                dx = bpos.x - epos.x
                dy = bpos.y - epos.y
                if (dx**2 + dy**2) ** 0.5 < self.HIT_RADIUS:
                    ctx.emit(
                        DamageEvent(
                            target=enemy_e, amount=bullet.damage, source="bullet"
                        )
                    )
                    ctx.emit(
                        LogEvent(f"子弹命中敌人 {enemy_e}，造成 {bullet.damage} 伤害")
                    )
                    to_despawn.append(bullet_e)
                    break

        for e in to_despawn:
            ctx.despawn(e)


class DamageSystem(System):
    """处理 DamageEvent，更新 Health。"""

    query = Query().rw(Health).ro_singleton(EventQueue).exclude(Dead)
    priority = 40

    def update(self, ctx: Context) -> None:
        for event in ctx.singleton(EventQueue).drain_type(DamageEvent):
            health = ctx.get(event.target, Health)
            if health is not None:
                health.current = max(0, health.current - event.amount)


class DeathSystem(System):
    """血量归零 → 打上 Dead 标签，发出日志。"""

    query = Query().ro(Health).exclude(Dead)
    priority = 50

    def update(self, ctx: Context) -> None:
        for entity, (health,) in ctx.iter(Health):
            if health.is_dead:
                ctx._world.add_component(entity, Dead())
                ctx.emit(LogEvent(f"实体 {entity} 死亡"))


class PlayerShootSystem(System):
    """玩家每 0.3 秒自动向最近敌人发射子弹。"""

    query = Query().ro(Position, Player, Enemy).ro_singleton(Time).exclude(Dead)
    priority = 15

    _cooldown: float = 0.0

    def update(self, ctx: Context) -> None:
        dt = ctx.singleton(Time).delta_scaled
        self._cooldown -= dt
        if self._cooldown > 0:
            return

        for player_e, (ppos, _) in ctx.iter(Position, Player):
            # 找所有存活敌人，锁定最近的
            nearest_e, nearest_pos, nearest_dist = None, None, float("inf")
            for e, (epos,) in ctx.iter(Position):
                if ctx.get(e, Enemy) and ctx.get(e, Dead) is None:
                    d = ((ppos.x - epos.x) ** 2 + (ppos.y - epos.y) ** 2) ** 0.5
                    if d < nearest_dist:
                        nearest_dist = d
                        nearest_e = e
                        nearest_pos = epos

            if nearest_pos is None:
                continue

            dx = nearest_pos.x - ppos.x
            dy = nearest_pos.y - ppos.y
            dist = (dx**2 + dy**2) ** 0.5 or 1
            speed = 200.0
            ctx.spawn().with_(
                Position(ppos.x, ppos.y),
                Velocity(dx / dist * speed, dy / dist * speed),
                Bullet(owner=player_e, damage=25),
            ).build()
            ctx.emit(LogEvent(f"玩家 {player_e} 向敌人 {nearest_e} 发射子弹！"))
            self._cooldown = 0.3
            break


class LogSystem(System):
    """从 EventQueue 读取 LogEvent 并打印。"""

    query = Query().ro_singleton(EventQueue)
    priority = 900

    def update(self, ctx: Context) -> None:
        t = ctx._world.get_singleton(Time)
        for event in ctx.singleton(EventQueue).drain_type(LogEvent):
            print(f"  [帧 {t.frame:03d}] {event.message}")


class SceneSwitchWatchSystem(System):
    """所有敌人死亡后请求切回菜单。"""

    query = Query().ro(Enemy).rw_singleton(SceneRequest)
    priority = 800
    _triggered = False

    def update(self, ctx: Context) -> None:
        if self._triggered:
            return
        alive_enemies = [e for e, _ in ctx.iter(Enemy) if ctx.get(e, Dead) is None]
        if len(alive_enemies) == 0:
            req = ctx.singleton_rw(SceneRequest)
            req.action = "switch"
            req.scene_id = "menu"
            self._triggered = True
            ctx.emit(LogEvent("所有敌人已消灭，返回主菜单！"))


# ================================================================== #
# Scenes
# ================================================================== #


class MenuScene(Scene):
    scene_id = "menu"

    def on_enter(self, world: World) -> None:
        print("\n=== 进入主菜单 ===")
        world.add_system(LogSystem(), stage="PostRender", scene_id=self.scene_id)

    def on_exit(self, world: World) -> None:
        print("=== 离开主菜单 ===\n")


class GameScene(Scene):
    scene_id = "game"

    def on_enter(self, world: World) -> None:
        print("=== 进入游戏场景 ===")

        # 注册系统
        for sys, stage in [
            (MovementSystem(), "Update"),
            (AiSystem(), "Update"),
            (PlayerShootSystem(), "Update"),
            (BulletSystem(), "PostUpdate"),
            (DamageSystem(), "PostUpdate"),
            (DeathSystem(), "PostUpdate"),
            (SceneSwitchWatchSystem(), "PostUpdate"),
            (LogSystem(), "PostRender"),
        ]:
            world.add_system(sys, stage=stage, scene_id=self.scene_id)

        # 创建玩家
        player = (
            world.spawn()
            .with_(Position(400, 500), Velocity(0, 0))
            .with_(Health(200))
            .tag(Player)
            .build()
        )
        self.track(player)
        print(f"  玩家创建: entity={player}, pos=(400, 500)")

        # 创建 3 个敌人
        enemies = [
            ("Alpha", 100, 200, 100),
            ("Beta", 300, 150, 120),
            ("Gamma", 500, 100, 80),
        ]
        for name, x, y, hp in enemies:
            e = (
                world.spawn()
                .with_(Position(x, y), Velocity(0, 0))
                .with_(Health(hp), Enemy(name))
                .build()
            )
            self.track(e)
            print(f"  敌人 {name} 创建: entity={e}, pos=({x}, {y}), hp={hp}")

    def on_exit(self, world: World) -> None:
        print("=== 离开游戏场景 ===")


# ================================================================== #
# 启动
# ================================================================== #


def main():
    print("★ star_world ECS Demo 启动 ★\n")

    runner = HeadlessRunner(max_frames=500, fps=60)

    app = (
        App()
        .add_module(CoreModule(GameConfig(fps=60, title="ECS Demo")))
        .set_runner(runner)
    )

    app.register_scene(MenuScene)
    app.register_scene(GameScene)

    # 初始场景：菜单
    app.scene_manager.activate("menu")

    # 1 秒后（60帧）切换到游戏
    # 用一个全局 System 控制切换时机
    class StartGameSystem(System):
        query = Query().ro_singleton(Time).rw_singleton(SceneRequest)
        _done = False

        def update(self, ctx: Context) -> None:
            if self._done:
                return
            if ctx.singleton(Time).frame >= 3:
                req = ctx.singleton_rw(SceneRequest)
                req.action = "switch"
                req.scene_id = "game"
                self._done = True
                ctx.emit(LogEvent("主菜单倒计时结束，切换到游戏！"))

    app.add_system(StartGameSystem(), stage="Update")

    app.run()

    print("\n★ Demo 结束 ★")


if __name__ == "__main__":
    main()
