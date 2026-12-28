from dataclasses import dataclass
from typing import Literal

from ..core.config import LUNA_MODEL, Settings


Complexity = Literal["light", "medium", "heavy"]


@dataclass(frozen=True)
class ModelAssignment:
    model: str
    effort: str
    reason: str


def assign_scene_model(complexity: Complexity, operations: list[str], settings: Settings) -> ModelAssignment:
    del operations
    return ModelAssignment(LUNA_MODEL, settings.OPENAI_REASONING_EFFORT_LUNA, f"{complexity} scene on Luna")


def planner_assignment(settings: Settings) -> ModelAssignment:
    return ModelAssignment(LUNA_MODEL, settings.OPENAI_REASONING_EFFORT_LUNA, "high-volume structured planning")
