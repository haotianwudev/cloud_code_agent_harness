from __future__ import annotations
from typing import Type

from harness.skill import Skill


class SkillRegistry:
    """
    Singleton registry mapping skill_id -> Skill subclass.
    Use @registry.register as a decorator on each Skill subclass.
    """

    _instance: SkillRegistry | None = None

    def __new__(cls) -> SkillRegistry:
        if cls._instance is None:
            instance = super().__new__(cls)
            instance._skills: dict[str, Type[Skill]] = {}
            cls._instance = instance
        return cls._instance

    def register(self, cls: Type[Skill]) -> Type[Skill]:
        """Decorator and direct-call registration. Returns the class unchanged."""
        skill_id = cls.meta.skill_id
        if skill_id in self._skills:
            raise ValueError(f"Duplicate skill_id '{skill_id}' — already registered.")
        self._skills[skill_id] = cls
        return cls

    def get(self, skill_id: str) -> Type[Skill]:
        """Return the Skill class for the given skill_id."""
        if skill_id not in self._skills:
            available = ", ".join(sorted(self._skills)) or "(none)"
            raise KeyError(
                f"Unknown skill '{skill_id}'. Available: {available}"
            )
        return self._skills[skill_id]

    def all(self) -> dict[str, Type[Skill]]:
        """Return a copy of the full skill registry."""
        return dict(self._skills)


# Module-level singleton — import this everywhere
registry = SkillRegistry()
