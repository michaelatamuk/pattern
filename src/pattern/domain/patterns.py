"""Pattern graph: taxonomy, prerequisite edges, readiness and learning order.

The graph is data. The seed file in ``resources/patterns.json`` is loaded into the
database at init; this module owns the rules that validate and traverse it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import Validation

FAMILIES = {
    "foundations": ("arrays", "math", "bit-manipulation"),
    "linear": (
        "two-pointers",
        "sliding-window",
        "binary-search",
        "intervals",
        "stacks",
        "queues",
        "linked-lists",
    ),
    "hierarchical": ("trees", "heaps", "tries", "union-find"),
    "search": ("graphs", "backtracking"),
    "optimisation": ("dp", "greedy"),
}


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    strength: str = "hard"
    rationale: str = ""


@dataclass
class PatternGraph:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    @classmethod
    def from_records(cls, patterns: list[dict[str, Any]], edges: list[dict[str, Any]]) -> PatternGraph:
        nodes = {str(item["id"]): dict(item) for item in patterns}
        parsed = [
            Edge(
                source=str(item["source"]),
                target=str(item["target"]),
                strength=str(item.get("strength", "hard")),
                rationale=str(item.get("rationale", "")),
            )
            for item in edges
        ]
        graph = cls(nodes=nodes, edges=parsed)
        graph.validate()
        return graph

    def validate(self) -> None:
        if not self.nodes:
            raise Validation("The pattern graph is empty")
        for edge in self.edges:
            if edge.source not in self.nodes or edge.target not in self.nodes:
                raise Validation(
                    f"Edge references an unknown pattern: {edge.source} -> {edge.target}"
                )
            if edge.source == edge.target:
                raise Validation(f"Self edge on {edge.source}")
        if self._cycle():
            raise Validation("The pattern graph contains a cycle")

    def _cycle(self) -> list[str] | None:
        state: dict[str, int] = {}
        stack: list[str] = []

        def visit(node: str) -> list[str] | None:
            if state.get(node) == 1:
                return stack[stack.index(node) :] + [node]
            if state.get(node) == 2:
                return None
            state[node] = 1
            stack.append(node)
            for edge in self.edges:
                if edge.source == node:
                    found = visit(edge.target)
                    if found:
                        return found
            stack.pop()
            state[node] = 2
            return None

        for node in self.nodes:
            found = visit(node)
            if found:
                return found
        return None

    def prerequisites(self, pattern_id: str, hard_only: bool = True) -> list[str]:
        return [
            edge.source
            for edge in self.edges
            if edge.target == pattern_id and (edge.strength == "hard" or not hard_only)
        ]

    def dependents(self, pattern_id: str) -> list[str]:
        return [edge.target for edge in self.edges if edge.source == pattern_id]

    def family(self, pattern_id: str) -> str:
        for family, members in FAMILIES.items():
            if pattern_id in members:
                return family
        return str(self.nodes.get(pattern_id, {}).get("family", "other"))

    def readiness(self, pattern_id: str, levels: dict[str, str]) -> dict[str, Any]:
        """A pattern is ready when every hard prerequisite is at least practiced."""
        needed = self.prerequisites(pattern_id)
        rank = {"untested": 0, "learning": 1, "practiced": 2, "transferred": 3, "mastered": 4}
        blockers = [
            item for item in needed if rank.get(levels.get(item, "untested"), 0) < rank["practiced"]
        ]
        return {
            "pattern_id": pattern_id,
            "ready": not blockers,
            "blockers": blockers,
            "prerequisites": needed,
        }

    def learning_order(self, levels: dict[str, str] | None = None) -> list[str]:
        """Topological order, preferring ready patterns with fewer prerequisites."""
        levels = levels or {}
        remaining = dict(self.nodes)
        order: list[str] = []
        while remaining:
            ready = [
                node
                for node in remaining
                if all(
                    edge.source in order or edge.source not in remaining
                    for edge in self.edges
                    if edge.target == node and edge.strength == "hard"
                )
            ]
            if not ready:  # defensive: validate() should have caught a cycle
                ready = list(remaining)
            ready.sort(
                key=lambda node: (
                    0 if self.readiness(node, levels)["ready"] else 1,
                    len(self.prerequisites(node)),
                    str(self.nodes[node].get("difficulty", "medium")),
                    node,
                )
            )
            chosen = ready[0]
            order.append(chosen)
            remaining.pop(chosen)
        return order
