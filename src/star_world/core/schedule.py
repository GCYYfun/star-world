"""Schedule — 按 Stage 有序执行 Systems。"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .system import System
    from .world import World

# 固定执行阶段顺序
STAGES: list[str] = [
    "PreUpdate",
    "Update",
    "PostUpdate",
    "PreRender",
    "Render",
    "PostRender",
]


class Schedule:
    """管理各 Stage 的 System 列表，每帧按顺序执行。"""

    def __init__(self) -> None:
        # stage -> list of (system, scene_id)
        self._stages: dict[str, list[tuple["System", str]]] = {
            stage: [] for stage in STAGES
        }

    def add_system(self, system: "System", stage: str, scene_id: str = "") -> None:
        if stage not in self._stages:
            raise ValueError(f"Unknown stage: {stage!r}. Valid stages: {STAGES}")
        self._stages[stage].append((system, scene_id))
        # 按 priority 升序排列（稳定排序）
        self._stages[stage].sort(key=lambda pair: pair[0].priority)

    def remove_scene_systems(self, scene_id: str) -> None:
        for stage in self._stages:
            self._stages[stage] = [
                (sys, sid) for sys, sid in self._stages[stage] if sid != scene_id
            ]

    def run(self, world: "World") -> None:
        from .system import Context  # 避免循环导入

        for stage in STAGES:
            for system, _scene_id in self._stages[stage]:
                ctx = Context(world, system.query)
                system.update(ctx)
