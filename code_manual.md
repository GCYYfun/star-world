# Star World SDK：AI 智能体开发指南

**Star World** 是一个现代化、纯 Python 的实体组件系统（ECS）游戏世界/环境开发框架。本指南专为 AI 代码助手和智能体编写，用于指导如何基于本框架零基础构建游戏、仿真器或强化学习环境。

## 1. 核心架构与设计哲学

Star World 严格遵循 **数据与逻辑分离** 的纯 ECS 模式，并提供跨后端的模块化支持。所有核心逻辑应当是**纯数据驱动**的，不依赖具体的渲染库。

*   **World & App**：`World` 是存储所有实体、组件和单例的全局容器；`App` 负责游戏主循环、插件（Module）的加载和场景切换。
*   **Entity（实体）**：实体只是一个 `int` 类型的全局唯一 ID，本身不包含任何代码逻辑。
*   **Component（组件）**：纯数据块。强制使用 Python `@dataclass` 进行定义，**绝不允许在组件内编写任何行为/业务方法**。
*   **System（系统）**：处理具体业务逻辑。系统本身不保存游戏状态，所有状态都存储在组件或全局单例中。它通过严格静态声明的 `Query` 来过滤自己所需的组件。
*   **Scene（场景）**：用于管理局部系统（Systems）和生命周期。进入场景时加载相关实体和逻辑；离开场景时，系统会自动解绑，被跟踪的实体（Tracked Entities）会自动销毁。
*   **Module（模块/后端）**：处理图形与物理的边界（如 `PygameModule`、`HeadlessModule`），为系统提供标准的事件流与渲染接口。

---

## 2. 核心元素开发规范

### 2.1 定义 Component 和 Singleton
普通组件绑定在实体上；单例组件（SingletonComponent）全局唯一，通常用于存储设置、全局状态（如分数、渲染缓冲）或系统间通信管道。

```python
from dataclasses import dataclass
from star_world import Component, SingletonComponent

@dataclass
class Pos(Component):
    x: float
    y: float

@dataclass
class PlayerTag(Component):
    speed: float = 100.0

@dataclass
class GameConfig(SingletonComponent):
    difficulty: int = 1
```

### 2.2 编写 System
AI 在编写 `System` 时**必须**遵循 `Query` 的严格声明，且永远只在 `update(self, ctx)` 内进行逻辑处理。

```python
from star_world import System, Query, Time

class MoveSystem(System):
    # 静态声明：读 Pos，写 Vel，读取单例 Time，排除拥有 Dead 组件的实体
    query = Query().rw(Pos).ro(Vel).ro_singleton(Time).exclude(Dead)
    priority = 20  # 优先级，数字越小越先执行

    def update(self, ctx):
        # 1. 获取单例
        dt = ctx.singleton(Time).delta_scaled
        
        # 2. 迭代实体和组件。注意：iter 参数顺序必须和期望返回的元组一致
        for entity, (pos, vel) in ctx.iter(Pos, Vel):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt
```

### 2.3 场景管理（Scene）
Scene 用于隔离不同阶段的逻辑（如 Menu、Game、GameOver）。

```python
from star_world import Scene

class GameScene(Scene):
    scene_id = "game"

    def on_enter(self, world):
        # 注册系统
        world.add_system(MoveSystem(), stage="Update", scene_id=self.scene_id)
        
        # 生成实体并使用 self.track 记录。这非常重要！
        e = world.spawn().with_(Pos(0, 0), PlayerTag()).build()
        self.track(e)  # 被 track 的实体会在 on_exit 时自动被回收清理

    def on_exit(self, world):
        # 退出时，所有 self.track(e) 关联的实体会被自动销毁，系统也会被自动卸载。
        pass
```

---

## 3. 🚨 AI 开发者必读：常见坑点与最佳实践 (Gotchas)

在让大模型生成相关逻辑时，**务必遵循以下特殊约定**，这是避免隐性 Bug 的关键所在。

### 🚨 避坑 1：动态实体的内存泄漏（必须由 Scene 跟踪）
如果 `System` 内部在游戏运行中动态生成了新实体（如：发射子弹、刷出新一波敌人），由于 System 本身没有生命周期感知，使用 `ctx.spawn()` 生成的实体将游离于 Scene 之外。一旦场景切换，它们**不会被自动清理**，导致下一局游戏出现”幽灵子弹”或“前一局敌人”。

**✅ 正确做法：将 Scene 实例传入 System 的构造函数中**

```python
class ShootSystem(System):
    query = Query().ro(Pos, PlayerTag)
    
    # 1. 允许初始化时传入当前的 scene 实例
    def __init__(self, scene=None):
        self.scene = scene

    def update(self, ctx):
        for e, (pos, p) in ctx.iter(Pos, PlayerTag):
            if should_shoot:
                bullet_e = ctx.spawn().with_(Pos(pos.x, pos.y), BulletTag()).build()
                # 2. 调用 scene.track 将动态实体挂载到当前生命周期下
                if self.scene: 
                    self.scene.track(bullet_e)

# 在 GameScene 中注册时：
class GameScene(Scene):
    def on_enter(self, world):
        world.add_system(ShootSystem(scene=self), stage="Update", scene_id=self.scene_id)
```

### 🚨 避坑 2：场景切换必须使用异步机制
永远不要在 `System` 内部直接调用 `SceneManager.switch`，这会破坏当前帧的迭代流程。
**✅ 正确做法：** 获取内置的 `SceneRequest` 单例进行异步调度。

```python
from star_world import SceneRequest

class DeathSystem(System):
    query = Query().rw_singleton(SceneRequest)
    
    def update(self, ctx):
        if player_is_dead:
            req = ctx.singleton_rw(SceneRequest)
            req.action = "switch"
            req.scene_id = "gameover"
```

### 🚨 避坑 3：事件流驱动（EventQueue）
ECS 没有回调函数。所有的外部输入（按键、鼠标）和跨模块通信（如开火事件、伤害事件）都必须走 `EventQueue` 收集。

```python
# 定义事件
@dataclass
class DamageEvent:
    target: int
    amount: int

# 消费事件
class DamageSystem(System):
    query = Query().ro_singleton(EventQueue).rw(Hp)
    
    def update(self, ctx):
        # 务必使用 drain_type，这会将指定类型的事件从队列中取出并清空
        for ev in ctx.singleton(EventQueue).drain_type(DamageEvent):
            hp = ctx.get(ev.target, Hp)
            if hp:
                hp.current -= ev.amount
```

### 🚨 避坑 4：组件数据的严格修改权限
如果你在 Query 中使用了 `ro(Component)`，那么在 `ctx.iter()` 返回的元组中，虽然你能拿到该对象引用，但**绝对不应该**去修改它的属性。如果需要修改，必须在 Query 中显式使用 `rw(Component)`。这对于框架后续实现无锁并行迭代至关重要。

### 🚨 避坑 5：渲染与逻辑彻底解耦
开发业务系统时，严禁 `import pygame`。一切图像或 UI 绘制，必须构造 `Command`（如：`FillCmd`, `PolyCmd`）并推送到 `RenderBuffer`。

```python
from star_world import RenderBuffer

class EntityRenderSys(System):
    query = Query().ro(Pos).ro_singleton(RenderBuffer)

    def update(self, ctx):
        buffer = ctx.singleton(RenderBuffer)
        for e, (pos,) in ctx.iter(Pos):
            # 将渲染指令装箱推入，由底层 Runner 最终解释
            buffer.push(PolyCmd(color=(255, 0, 0), pts=[(pos.x, pos.y), ...]))
```

---

## 4. 最小化应用启动模板

以下是 AI 生成应用入口时推荐的标准化结构：

```python
from star_world import App, CoreModule
from star_world.backends.pygame import PygameModule

def main():
    app = App()
    
    # 加载系统模块
    app.add_module(CoreModule())
    app.add_module(PygameModule(clear_color=(0, 0, 0))) # 使用内置 pygame 后端
    
    # 注册你的场景
    app.register_scene(MyMenuScene)
    app.register_scene(MyGameScene)
    
    # 激活初始场景并运行主循环
    app.scene_manager.activate("menu")
    app.run()

if __name__ == "__main__":
    main()
```

阅读并深刻理解这些约定，将极大提升大模型在使用 Star World 框架进行 Agentic Coding 时的鲁棒性和一次性通过率！
