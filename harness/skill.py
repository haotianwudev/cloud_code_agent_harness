from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PortSchema:
    """Describes a single input or output port on a skill."""
    name: str
    type: str           # "int" | "str" | "float" | "bool" | "any"
    description: str = ""
    required: bool = True
    default: Any = None


@dataclass
class SkillMeta:
    """Static metadata declared by every skill class."""
    skill_id: str
    display_name: str
    description: str
    inputs: list = field(default_factory=list)   # list[PortSchema]
    outputs: list = field(default_factory=list)  # list[PortSchema]


class Skill(ABC):
    """
    Base class for all agent skills.

    Subclasses MUST define:
      - class attribute `meta: SkillMeta`
      - method `execute(inputs: dict[str, Any]) -> dict[str, Any]`
    """

    meta: SkillMeta

    @abstractmethod
    def execute(self, inputs: dict[str, Any]) -> dict[str, Any]:
        """
        Receives resolved inputs keyed by PortSchema.name.
        Returns outputs keyed by PortSchema.name.
        Raise any exception to abort the workflow with an error.
        """
        ...

    def validate_inputs(self, inputs: dict[str, Any]) -> dict[str, Any]:
        """Fill defaults and raise ValueError on missing required inputs."""
        resolved = {}
        for port in self.meta.inputs:
            if port.name in inputs:
                resolved[port.name] = inputs[port.name]
            elif not port.required:
                resolved[port.name] = port.default
            else:
                raise ValueError(
                    f"Skill '{self.meta.skill_id}': required input '{port.name}' is missing"
                )
        return resolved

    def validate_outputs(self, outputs: dict[str, Any]) -> None:
        """Raise ValueError if any declared output key is absent from outputs."""
        declared = {p.name for p in self.meta.outputs}
        missing = declared - outputs.keys()
        if missing:
            raise ValueError(
                f"Skill '{self.meta.skill_id}': execute() did not return "
                f"declared output(s): {missing}"
            )
