"""Component 基类和 SingletonComponent 基类。"""


class Component:
    """所有 ECS 组件的基类（使用 dataclass 装饰）。"""
    pass


class SingletonComponent(Component):
    """全局唯一组件的基类，每种类型对应唯一一个 Entity。"""
    pass
