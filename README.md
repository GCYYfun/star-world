# Star World 🌟

**Star World** 是一个基于Python的实体组件系统（ECS）游戏和环境仿真框架。

## ✨ 核心特性

- 🚀 **纯正的 ECS 架构**：严格的实体（Entity）、组件（Component）、系统（System）分离设计。组件仅作为纯数据类（`@dataclass`），不含任何逻辑。
- 🧩 **高度解耦的后端（Engine-Agnostic）**：核心库（Core）**零外部依赖**。你可以轻松将其挂载到 Pygame、Pyglet 或是用于强化学习的无头（Headless）服务端。
- 🔍 **静态 Query 过滤系统**：通过 `Query().rw(Pos).ro(Vel).exclude(Dead)` 实现高性能、安全的数据依赖隔离。
- 🎬 **场景与生命周期管理**：内置 `Scene` 和 `SceneManager`，原生支持实体级的自动垃圾回收（Tracked Entities），彻底告别场景切换时的脏数据残留。
- ⚡️ **单例与事件流**：提供 `SingletonComponent` 与 `EventQueue` 进行全局通信和状态同步，拒绝面条代码（Spaghetti Code）与回调地狱。

---

## 📦 安装与开始

由于 `star-world` 是一个标准 SDK，推荐在你的游戏或环境项目中直接作为依赖安装。

使用 `uv` 初始化你的项目并添加依赖：

```bash
uv init my_game
cd my_game
uv add star-world
```

如果你想使用附带的 `pygame` 渲染后端：
```bash
uv add "star-world[pygame]"
```

---

## 🎮 快速运行演示（Demo）

项目中内置了一款基于 `star_world ECS` + `pygame-ce` 开发的炫酷太空射击游戏。

```bash
uv run pygame_demo.py
```
> **操作方式**： 
> - 按 **空格键 (Space)** 从主界面进入游戏。
> - 使用 **W/A/S/D** 或 **方向键** 移动飞船。
> - 靠近红色敌机后，飞船会自动开火。

---

## 💡 使用范例 (Quick Start)

定义组件（纯数据）：
```python
from dataclasses import dataclass
from star_world import Component

@dataclass
class Position(Component):
    x: float
    y: float

@dataclass
class Velocity(Component):
    vx: float
    vy: float
```

编写业务系统（纯逻辑）：
```python
from star_world import System, Query, Time

class MoveSystem(System):
    # 静态声明：读写 Position，只读 Velocity，全局读取 Time
    query = Query().rw(Position).ro(Velocity).ro_singleton(Time)
    
    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        for entity, (pos, vel) in ctx.iter(Position, Velocity):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt
```

启动游戏（App）：
```python
from star_world import App, CoreModule
from star_world.backends.pygame import PygameModule

app = App()
app.add_module(CoreModule())
app.add_module(PygameModule(clear_color=(5, 5, 18))) # 注入渲染库

app.world.spawn().with_(Position(100, 100), Velocity(50, 0)).build()

# 开始游戏循环
app.run()
```

---

## 📚 开发者文档

本手册是为语言模型编写的开发手册。如果你需要为 `star_world` 框架添加新功能、修复 bug 或扩展组件系统，请直接阅读以下文档：
👉 [**`code_manual.md`**](./code_manual.md)

## 📝 许可证 (License)

MIT License.
