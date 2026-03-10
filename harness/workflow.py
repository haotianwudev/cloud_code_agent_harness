from __future__ import annotations
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class NodeDef:
    id: str
    skill_id: str
    display_name: str
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class EdgeDef:
    from_node: str
    to_node: str


@dataclass
class WorkflowDef:
    workflow_id: str
    name: str
    description: str
    nodes: list[NodeDef]
    edges: list[EdgeDef]

    @classmethod
    def from_file(cls, path: str) -> WorkflowDef:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        nodes = [NodeDef(**n) for n in raw["nodes"]]
        edges = [EdgeDef(**e) for e in raw["edges"]]
        return cls(
            workflow_id=raw["workflow_id"],
            name=raw["name"],
            description=raw.get("description", ""),
            nodes=nodes,
            edges=edges,
        )
