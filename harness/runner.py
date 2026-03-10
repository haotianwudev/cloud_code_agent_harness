from __future__ import annotations
import re
import time
from collections import defaultdict, deque
from typing import Any, Callable

from harness.workflow import WorkflowDef, NodeDef
from harness.registry import registry

# Matches "{{node_id.output_key}}" — word chars and underscores only
_TEMPLATE_RE = re.compile(r"\{\{(\w+)\.(\w+)\}\}")


class WorkflowRunner:
    """
    Executes a WorkflowDef:
      1. Topological sort nodes via edges (Kahn's algorithm).
      2. For each node: resolve input templates, validate, execute, store outputs.
      3. Report progress via an optional callback.
    """

    def __init__(
        self,
        workflow: WorkflowDef,
        progress_cb: Callable[[str], None] | None = None,
    ):
        self.workflow = workflow
        self.progress_cb = progress_cb or (lambda msg: None)
        self._outputs: dict[str, dict[str, Any]] = {}

    def run(self) -> dict[str, dict[str, Any]]:
        """
        Execute all nodes in dependency order.
        Returns {node_id: output_dict} for every node.
        """
        order = self._topological_sort()
        node_map = {n.id: n for n in self.workflow.nodes}
        for node_id in order:
            self._run_node(node_map[node_id])
        return dict(self._outputs)

    # ------------------------------------------------------------------

    def _topological_sort(self) -> list[str]:
        """Kahn's algorithm. Raises RuntimeError on cycle."""
        all_ids = {n.id for n in self.workflow.nodes}
        in_degree: dict[str, int] = {nid: 0 for nid in all_ids}
        successors: dict[str, list[str]] = defaultdict(list)

        for edge in self.workflow.edges:
            in_degree[edge.to_node] += 1
            successors[edge.from_node].append(edge.to_node)

        queue = deque(nid for nid, deg in in_degree.items() if deg == 0)
        order: list[str] = []

        while queue:
            nid = queue.popleft()
            order.append(nid)
            for succ in successors[nid]:
                in_degree[succ] -= 1
                if in_degree[succ] == 0:
                    queue.append(succ)

        if len(order) != len(all_ids):
            raise RuntimeError("Workflow contains a cycle — cannot execute.")

        return order

    def _resolve_value(self, value: Any) -> Any:
        """
        If value is "{{node_id.key}}" (full match), return the typed output value.
        If the template is embedded in a longer string, interpolate as str.
        Non-strings pass through unchanged.
        """
        if not isinstance(value, str):
            return value

        stripped = value.strip()
        # Full-match: preserve original type (e.g. int stays int)
        match = _TEMPLATE_RE.fullmatch(stripped)
        if match:
            node_id, key = match.group(1), match.group(2)
            return self._lookup(node_id, key)

        # Partial interpolation: coerce to str
        def replace(m: re.Match) -> str:
            return str(self._lookup(m.group(1), m.group(2)))

        return _TEMPLATE_RE.sub(replace, value)

    def _lookup(self, node_id: str, key: str) -> Any:
        if node_id not in self._outputs:
            raise RuntimeError(
                f"Template references node '{node_id}' which has not run yet. "
                f"Check your edge definitions."
            )
        if key not in self._outputs[node_id]:
            available = list(self._outputs[node_id].keys())
            raise RuntimeError(
                f"Node '{node_id}' has no output key '{key}'. Available: {available}"
            )
        return self._outputs[node_id][key]

    def _resolve_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        return {k: self._resolve_value(v) for k, v in parameters.items()}

    def _run_node(self, node: NodeDef) -> None:
        self.progress_cb(
            f"[{node.id}] Starting '{node.display_name}' (skill: {node.skill_id})"
        )
        start = time.monotonic()

        skill_cls = registry.get(node.skill_id)
        skill = skill_cls()

        resolved = self._resolve_parameters(node.parameters)
        validated = skill.validate_inputs(resolved)

        self.progress_cb(f"[{node.id}] Executing...")
        outputs = skill.execute(validated)
        skill.validate_outputs(outputs)

        elapsed = time.monotonic() - start
        self.progress_cb(f"[{node.id}] Done in {elapsed:.2f}s. Outputs: {outputs}")
        self._outputs[node.id] = outputs
