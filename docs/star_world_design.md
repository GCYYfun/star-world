# star_world — SDK 设计文档

> 现代 Python ECS 游戏框架 SDK  
> `uv init star_world` · Python ≥ 3.13 · 零依赖核心

---

## 一、设计原则

| 原则 | 说明 |
|------|------|
| **概念最小化** | 仅 Entity / Component / SingletonComponent / System / World / Scene |
| **Stateless System** | System 无状态，所有状态存于 World |
| **声明式依赖** | System 通过类变量 `query` 静态声明 RO/RW 访问，供调度器分析 |
| **Query 独立模块** | Query 可单独使用，也作为 System 的静态依赖声明 |
| **ctx 约束访问** | `update(ctx)` 的 ctx 仅暴露 query 声明范围内的数据 |
| **Scene 是使用层** | Scene 是开发时的组织单元，ECS 在 Scene 内运行 |
| **App 是顶级** | App 拥有唯一 World + SceneManager，所有 Scene 共享同一 World |
| **Module 组装** | 功能以 Module 为单元打包注册到 App |
| **零依赖核心** | `star_world.core` 纯 Python，无任何第三方依赖 |

---

## 二、整体层次

```
App（顶级，唯一实例）
├── World（唯一，所有 Scene 共享）
│   ├── Entities + Components
│   ├── SingletonComponents（Time, RenderBuffer, EventQueue, SceneRequest...）
│   └── Schedule（按 Stage 执行所有激活 Scene 的 Systems）
├── SceneManager（独立业务类，App 持有，非 Component）
└── Runner（主循环：pygame / headless / async）

Scene（开发时概念）
├── on_enter(world)：注册 Systems，创建并跟踪实体
├── on_exit(world)：额外清理（实体和 Systems 自动销毁）
├── on_pause / on_resume：场景栈用
└── _entities：内部记录本场景创建的实体，退出时全部销毁
```

**核心关系**：Scene 使用 ECS，不是 ECS 的容器。

---

## 三、核心概念（6个）

| 概念 | 类型 | 说明 |
|------|------|------|
| **Entity** | `int` | 纯 ID，无行为，无数据 |
| **Component** | `dataclass` | 纯数据，挂在 Entity 上 |
| **SingletonComponent** | `dataclass` | Component 子类，全局唯一，各自有独立 Entity |
| **System** | `class` | Stateless 逻辑，静态声明 Query 依赖 |
| **World** | `class` | 容器：管理 Entity/Component/System/Schedule |
| **Scene** | `class` | 开发时组织单元，向 World 注册 Systems 和实体 |

> **没有 Resource**。Time、RenderBuffer、EventQueue 等全部用 SingletonComponent 表达，概念统一。

---

## 四、Entity & Component

```python
from dataclasses import dataclass, field
from star_world import Component, SingletonComponent

# Component：纯数据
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

# Tag Component：空 dataclass，仅用于过滤
@dataclass
class Player(Component):
    pass

@dataclass
class Dead(Component):
    pass

@dataclass
class Enemy(Component):
    pass
```

---

## 五、SingletonComponent

**规则**：每种类型对应一个独立的、专属的 Entity，World 强制全局唯一。

```
Entity 100 → Time              (SingletonComponent)
Entity 101 → RenderBuffer      (SingletonComponent)
Entity 102 → EventQueue        (SingletonComponent)
Entity 103 → SceneRequest      (SingletonComponent)
Entity 104 → GameConfig        (SingletonComponent)
```

底层倒排索引 `Time → {100}`，集合永远只有一个元素，查询 O(1)。

### 内置 SingletonComponent

```python
@dataclass
class Time(SingletonComponent):
    delta: float = 0.0          # 本帧时间差（秒）
    elapsed: float = 0.0        # 逻辑时间（受 scale 影响）
    elapsed_real: float = 0.0   # 真实时间
    scale: float = 1.0          # 0=暂停, 0.5=慢动作, 2=快进
    frame: int = 0

    @property
    def delta_scaled(self) -> float:
        return self.delta * self.scale


@dataclass
class RenderBuffer(SingletonComponent):
    """渲染命令缓冲 — System 写入，Runner 每帧 flush"""
    _commands: list = field(default_factory=list, repr=False)

    def push(self, cmd) -> None:
        self._commands.append(cmd)

    def flush(self) -> list:
        cmds = self._commands.copy()
        self._commands.clear()
        return cmds


@dataclass
class EventQueue(SingletonComponent):
    """帧内事件队列 — 帧末自动清空"""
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
    """System 请求场景切换的桥梁（纯数据）"""
    action: str = ""        # "switch" | "switch_multi" | "push" | "pop"
    scene_id: str = ""
    extra: list = field(default_factory=list)

    def clear(self) -> None:
        self.action = ""
        self.scene_id = ""
        self.extra.clear()


@dataclass
class GameConfig(SingletonComponent):
    width: int = 1280
    height: int = 720
    fps: int = 60
    title: str = "star_world Game"
    headless: bool = False
```

---

## 六、Query — 独立链式模块

Query 是独立对象，可单独使用，也作为 System 类变量的静态声明。

```python
from star_world.query import Query

# 两种写法均支持：逐个 或 批量
q = (
    Query()
    .rw(Position)               # 单个，读写
    .ro(Velocity, Health)       # 批量，只读
    .ro_singleton(Time)         # 只读 SingletonComponent
    .rw_singleton(RenderBuffer) # 读写 SingletonComponent
    .exclude(Dead, UIEntity)    # 排除
)
```

| 方法 | 模式 | 说明 |
|------|------|------|
| `.ro(A, B, ...)` | Read-Only | 只读 Component |
| `.rw(A, B, ...)` | Read-Write | 可读写 Component |
| `.ro_singleton(T)` | RO | 只读 SingletonComponent |
| `.rw_singleton(T)` | RW | 读写 SingletonComponent |
| `.exclude(T, ...)` | Filter | 排除含该 Component 的实体 |

**静态声明的价值**：调度器读取 `system.query`，自动保证"写 A 的 System"先于"读 A 的 System"执行，防止读中写问题。

---

## 七、System — Stateless

```python
from abc import ABC, abstractmethod
from star_world import System, Context
from star_world.query import Query

class System(ABC):
    query: Query = Query()   # 静态声明数据依赖
    priority: int = 100      # 同 Stage 内执行顺序（越小越先）

    @abstractmethod
    def update(self, ctx: "Context") -> None: ...

    def on_start(self, ctx: "Context") -> None: pass
    def on_stop(self, ctx: "Context") -> None: pass
```

### 示例

```python
# 运动系统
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
        for entity, (pos, vel) in ctx.iter(Position, Velocity):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt


# 精灵渲染系统（写入 RenderBuffer）
class SpriteRenderSystem(System):
    query = (
        Query()
        .ro(Position, SpriteComponent)
        .rw_singleton(RenderBuffer)
        .exclude(Dead, UIEntity)
    )
    priority = 900

    def update(self, ctx: Context) -> None:
        buf = ctx.singleton_rw(RenderBuffer)
        for entity, (pos, sprite) in ctx.iter(Position, SpriteComponent):
            buf.push(DrawSpriteCmd(sprite.surface, (pos.x, pos.y), sprite.layer))


# 伤害系统（读 EventQueue）
class DamageSystem(System):
    query = Query().rw(Health).ro_singleton(EventQueue)
    priority = 30

    def update(self, ctx: Context) -> None:
        for event in ctx.singleton(EventQueue).drain_type(DamageEvent):
            health = ctx.get(event.target, Health)
            if health:
                health.current = max(0, health.current - event.amount)
```

---

## 八、Context — 受约束的轻量访问器

```python
class Context:
    """由调度器为每个 System 创建，只暴露 query 声明范围内的数据"""

    def iter(self, *types) -> Iterator[tuple[Entity, tuple]]: ...
    def get(self, entity: Entity, comp_type: type[C]) -> C | None: ...
    def singleton(self, comp_type: type[C]) -> C: ...        # ro_singleton
    def singleton_rw(self, comp_type: type[C]) -> C: ...     # rw_singleton
    def spawn(self) -> "EntityBuilder": ...
    def despawn(self, entity: Entity) -> None: ...           # 帧末执行
    def emit(self, event) -> None: ...                       # 写入 EventQueue
```

---

## 九、World

```python
class World:
    def __init__(self):
        self._entities: dict[Entity, dict[type, Component]] = {}
        self._comp_index: defaultdict[type, set[Entity]] = defaultdict(set)
        self._singleton_index: dict[type, Entity] = {}
        self._entity_counter: int = 0
        self._schedule: Schedule = Schedule()
        self._pending_despawn: set[Entity] = set()

    # 实体
    def spawn(self) -> EntityBuilder: ...
    def despawn(self, entity: Entity) -> None: ...
    def despawn_by_scene(self, entities: set[Entity]) -> None: ...

    # 组件
    def add_component(self, entity: Entity, comp: Component) -> None: ...
    def get_component(self, entity: Entity, comp_type: type[C]) -> C | None: ...
    def remove_component(self, entity: Entity, comp_type: type) -> bool: ...

    # SingletonComponent（各自独立 Entity）
    def add_singleton(self, comp: SingletonComponent) -> Entity: ...
    def get_singleton(self, comp_type: type[C]) -> C: ...
    def has_singleton(self, comp_type: type) -> bool: ...

    # System
    def add_system(self, system: System, stage: str = "Update",
                   scene_id: str = "") -> None: ...
    def remove_scene_systems(self, scene_id: str) -> None: ...

    def tick(self, dt: float) -> None:
        """执行一帧：更新 Time → Schedule → 清理销毁队列 → 清理事件"""
        t = self.get_singleton(Time)
        t.delta = dt
        t.elapsed_real += dt
        t.elapsed += dt * t.scale
        t.frame += 1

        self._schedule.run(self)

        for e in self._pending_despawn:
            self._destroy(e)
        self._pending_despawn.clear()

        self.get_singleton(EventQueue).clear()
```

---

## 十、Schedule — 执行阶段

```
PreUpdate → Update → PostUpdate → PreRender → Render → PostRender
```

| Stage | 典型用途 |
|-------|---------|
| `PreUpdate` | 输入采集、事件分发、场景切换检测 |
| `Update` | 主逻辑：移动、AI、物理 |
| `PostUpdate` | 碰撞响应、伤害结算 |
| `PreRender` | 动画、相机 |
| `Render` | 生成渲染命令到 RenderBuffer |
| `PostRender` | 清理、统计 |

同 Stage 内按 `priority` 升序执行。

---

## 十一、EntityBuilder

```python
# 普通实体
player = (
    world.spawn()
    .with_(Position(100, 200), Velocity(0, 0))
    .with_(Health(100), SpriteComponent("player.png"))
    .tag(Player)
    .build()
)
```

---

## 十二、Scene — 开发时组织单元

**Scene 不是 ECS 的容器，而是使用 ECS 的方式。**

```python
class Scene(ABC):
    scene_id: str = ""

    def __init__(self):
        self._entities: set[int] = set()  # 内部跟踪本场景创建的实体

    @abstractmethod
    def on_enter(self, world: World) -> None: ...
    def on_exit(self, world: World) -> None: pass
    def on_pause(self, world: World) -> None: pass
    def on_resume(self, world: World) -> None: pass

    def _track(self, entity: int) -> int:
        self._entities.add(entity)
        return entity

    def _cleanup(self, world: World) -> None:
        """退出时：销毁所有实体 + 注销场景 Systems"""
        for entity in self._entities:
            world.despawn(entity)
        self._entities.clear()
        world.remove_scene_systems(self.scene_id)
```

### Scene 内创建实体

```python
class GameplayScene(Scene):
    scene_id = "gameplay"

    def on_enter(self, world: World) -> None:
        # 注册本场景 Systems
        world.add_system(MovementSystem(),   stage="Update",     scene_id=self.scene_id)
        world.add_system(PhysicsSystem(),    stage="Update",     scene_id=self.scene_id)
        world.add_system(CollisionSystem(),  stage="PostUpdate", scene_id=self.scene_id)
        world.add_system(CameraSystem(),     stage="PreRender",  scene_id=self.scene_id)

        # 创建实体（用 _track 记录，退出时自动销毁）
        self._track(
            world.spawn()
            .with_(Position(100, 400), Velocity(0, 0))
            .with_(Health(100), SpriteComponent("player.png"))
            .tag(Player)
            .build()
        )


class HUDScene(Scene):
    scene_id = "hud"

    def on_enter(self, world: World) -> None:
        world.add_system(HealthBarSystem(), stage="Render", scene_id=self.scene_id)
        self._track(
            world.spawn()
            .with_(UITransform(10, 10, 200, 30))
            .with_(TextContent("HP: 100"))
            .tag(UIEntity)
            .build()
        )
```

---

## 十三、SceneManager — 独立业务类

SceneManager 含业务逻辑，不适合作为 Component，由 App 持有。

```python
class SceneManager:
    def __init__(self, world: World):
        self._world = world
        self._registry: dict[str, type[Scene]] = {}
        self._active: dict[str, Scene] = {}
        self._stack: list[dict[str, Scene]] = []

    def register(self, scene_class: type[Scene]) -> None:
        self._registry[scene_class.scene_id] = scene_class

    def activate(self, scene_id: str) -> None:
        if scene_id in self._active:
            return
        scene = self._registry[scene_id]()
        scene.on_enter(self._world)
        self._active[scene_id] = scene

    def deactivate(self, scene_id: str) -> None:
        if scene_id not in self._active:
            return
        scene = self._active.pop(scene_id)
        scene.on_exit(self._world)
        scene._cleanup(self._world)

    def switch(self, scene_id: str) -> None:
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        self.activate(scene_id)

    def switch_multi(self, *scene_ids: str) -> None:
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        for sid in scene_ids:
            self.activate(sid)

    def push(self, scene_id: str) -> None:
        """压栈：保留当前场景，叠加新场景（如暂停菜单）"""
        self._stack.append(dict(self._active))
        for scene in self._active.values():
            scene.on_pause(self._world)
        self.activate(scene_id)

    def pop(self) -> None:
        """出栈：关闭当前，恢复上一层"""
        for sid in list(self._active.keys()):
            self.deactivate(sid)
        if self._stack:
            prev = self._stack.pop()
            self._active = prev
            for scene in self._active.values():
                scene.on_resume(self._world)
```

### System 触发场景切换（通过 SceneRequest）

```python
# System 不能直接调用 SceneManager，通过 SceneRequest 桥接
class MenuInputSystem(System):
    query = Query().ro_singleton(EventQueue).rw_singleton(SceneRequest)

    def update(self, ctx: Context) -> None:
        req = ctx.singleton_rw(SceneRequest)
        for event in ctx.singleton(EventQueue).drain_type(ButtonClickedEvent):
            if event.button_id == "start_game":
                req.action = "switch_multi"
                req.scene_id = "gameplay"
                req.extra = ["hud"]

# App 主循环在 world.tick() 后处理 SceneRequest
class App:
    def _handle_scene_request(self) -> None:
        req = self.world.get_singleton(SceneRequest)
        if not req.action:
            return
        match req.action:
            case "switch":       self.scene_manager.switch(req.scene_id)
            case "switch_multi": self.scene_manager.switch_multi(req.scene_id, *req.extra)
            case "push":         self.scene_manager.push(req.scene_id)
            case "pop":          self.scene_manager.pop()
        req.clear()
```

---

## 十四、持久化实体

在 App 初始化阶段（Scene 之外）创建的实体，任何 Scene 切换都不会影响它：

```python
# App 启动时创建，不属于任何 Scene，永久存在
app.world.spawn().with_(AudioManager(), GameSettings()).build()
app.world.spawn().with_(PlayerSaveData(level=3, score=1500)).build()
```

---

## 十五、Module — 功能打包单元

```python
class Module(ABC):
    @abstractmethod
    def setup(self, app: "App") -> None: ...


class TimeModule(Module):
    def setup(self, app: App) -> None:
        app.world.add_singleton(Time())
        app.world.add_singleton(EventQueue())
        app.world.add_singleton(RenderBuffer())
        app.world.add_singleton(SceneRequest())


class PygameModule(Module):
    def setup(self, app: App) -> None:
        app.set_runner(PygameRunner())
        app.world.add_system(PygameInputSystem(), stage="PreUpdate")


class UIModule(Module):
    def setup(self, app: App) -> None:
        app.world.add_system(UIInteractSystem(), stage="PostUpdate")
        app.world.add_system(UIRenderSystem(),   stage="Render")
```

---

## 十六、App — 顶级入口

```python
class App:
    def __init__(self):
        self.world = World()
        self.scene_manager = SceneManager(self.world)
        self._runner: IRunner | None = None

    def add_module(self, module: Module) -> "App":
        module.setup(self)
        return self

    def add_system(self, system: System, stage: str = "Update") -> "App":
        self.world.add_system(system, stage)
        return self

    def set_runner(self, runner: IRunner) -> "App":
        self._runner = runner
        return self

    def run(self) -> None:
        self._runner.run(self)   # 传入 App，Runner 可调用 _handle_scene_request
```

### 完整启动示例

```python
app = (
    App()
    .add_module(TimeModule())
    .add_module(PygameModule())
    .add_module(UIModule())
    .add_module(MyGameModule())   # 注册全局 Systems
)

# 注册场景
app.scene_manager.register(MainMenuScene)
app.scene_manager.register(GameplayScene)
app.scene_manager.register(HUDScene)
app.scene_manager.register(PauseMenuScene)

# 持久化实体（在 Scene 之外）
app.world.spawn().with_(AudioManager()).build()

# 初始场景
app.scene_manager.activate("main_menu")

app.run()
```

---

## 十七、Runner — Engine 薄层

```python
class IRunner(ABC):
    @abstractmethod
    def run(self, app: App) -> None: ...


class PygameRunner(IRunner):
    def run(self, app: App) -> None:
        import pygame, time
        pygame.init()
        cfg = app.world.get_singleton(GameConfig)
        screen = pygame.display.set_mode((cfg.width, cfg.height))
        pygame.display.set_caption(cfg.title)
        clock = pygame.time.Clock()
        eq = app.world.get_singleton(EventQueue)
        last = time.perf_counter()

        while True:
            now = time.perf_counter()
            dt = min(now - last, 0.05)
            last = now

            # 1. 输入 → EventQueue
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                eq.push(_pygame_to_event(event))

            # 2. ECS 一帧
            app.world.tick(dt)

            # 3. 场景切换
            app._handle_scene_request()

            # 4. flush 渲染
            screen.fill((0, 0, 0))
            for cmd in app.world.get_singleton(RenderBuffer).flush():
                cmd.execute(screen)
            pygame.display.flip()
            clock.tick(cfg.fps)

        pygame.quit()
```

---

## 十八、典型游戏流程

```
App 启动
  │ scene_manager.activate("main_menu")
  ▼
主菜单运行
  │ 玩家点击"开始" → MenuInputSystem 写 SceneRequest
  │ App 处理 → scene_manager.switch_multi("gameplay", "hud")
  ▼
gameplay + hud 同时运行
  │ 玩家按 ESC → PauseSystem 写 SceneRequest(push, "pause_menu")
  │ App 处理 → scene_manager.push("pause_menu")
  ▼
pause_menu 叠加在上方，gameplay + hud 暂停
  │ 点击"继续" → scene_manager.pop()
  ▼
恢复 gameplay + hud
```

---

## 十九、包结构

```
star_world/
├── pyproject.toml
├── star_world_design.md        ← 本文件
├── src/
│   └── star_world/
│       ├── __init__.py
│       ├── core/
│       │   ├── types.py        # Entity, AccessMode
│       │   ├── component.py    # Component, SingletonComponent
│       │   ├── world.py        # World
│       │   ├── system.py       # System, Context
│       │   ├── query.py        # Query（独立模块）
│       │   ├── schedule.py     # Schedule, Stage
│       │   └── builder.py      # EntityBuilder
│       ├── singletons.py       # Time, RenderBuffer, EventQueue, SceneRequest, GameConfig
│       ├── scene.py            # Scene, SceneManager
│       ├── app.py              # App, Module, IRunner
│       ├── ui/
│       │   ├── components.py   # UITransform, ButtonStyle, ButtonState, ButtonId...
│       │   ├── systems.py      # UIInteractSystem, UIRenderSystem
│       │   └── module.py       # UIModule
│       └── backends/
│           ├── pygame/
│           │   ├── runner.py   # PygameRunner
│           │   ├── events.py   # pygame → star_world Event 转换
│           │   └── module.py   # PygameModule
│           └── headless/
│               └── runner.py   # HeadlessRunner（CI/测试）
└── tests/
    ├── test_world.py
    ├── test_query.py
    ├── test_system.py
    └── test_scene.py
```

### 依赖分组

```toml
[project]
name = "star-world"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = []

[project.optional-dependencies]
pygame = ["pygame"]
dev    = ["pytest", "ruff", "mypy"]
full   = ["star-world[pygame]"]
```