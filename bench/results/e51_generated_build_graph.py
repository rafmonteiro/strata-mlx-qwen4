"""
Robust build-dependency planner.

Public API:
    class CycleError(ValueError): ...
    def analyze_build(tasks: Mapping[str, Mapping[str, object]]) -> dict: ...

The planner validates input, detects cycles iteratively, and for a DAG
computes a lexicographically smallest topological order, earliest/latest
start/finish times, slack, makespan, and the lexicographically smallest
source-to-sink critical path.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from typing import Iterable, Mapping, Tuple


class CycleError(ValueError):
    """Raised when the dependency graph contains a directed cycle.

    Attributes:
        cycle: A tuple of task names describing a real directed cycle in the
            dependency-to-dependent orientation, with the starting node
            repeated at the end.
    """

    def __init__(self, cycle: Tuple[str, ...]) -> None:
        super().__init__(f"Cycle detected: {cycle}")
        self.cycle = cycle


def _is_valid_task_name(name: object) -> bool:
    return isinstance(name, str) and name != ""


def _validate_tasks(tasks: Mapping[str, Mapping[str, object]]) -> dict[str, dict[str, object]]:
    """Validate the outer mapping and each task record.

    Returns a normalized dict mapping task name -> {"duration": int, "deps": tuple[str, ...]}.
    Raises ValueError on any invalid input.
    """
    if not isinstance(tasks, Mapping):
        raise ValueError("tasks must be a Mapping")

    normalized: dict[str, dict[str, object]] = {}

    for name, record in tasks.items():
        if not _is_valid_task_name(name):
            raise ValueError(f"Task name must be a nonempty string: {name!r}")

        if not isinstance(record, Mapping):
            raise ValueError(f"Task record for {name!r} must be a Mapping")

        keys = set(record.keys())
        if keys != {"duration", "deps"}:
            raise ValueError(
                f"Task record for {name!r} must have exactly keys 'duration' and 'deps', got {keys}"
            )

        duration = record["duration"]
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
            raise ValueError(f"Duration for {name!r} must be a nonnegative integer")

        deps_raw = record["deps"]
        if isinstance(deps_raw, (str, bytes)):
            raise ValueError(f"deps for {name!r} must be an iterable of strings, not {type(deps_raw).__name__}")

        if not isinstance(deps_raw, Iterable):
            raise ValueError(f"deps for {name!r} must be an iterable")

        deps: list[str] = []
        seen: set[str] = set()
        for dep in deps_raw:
            if not _is_valid_task_name(dep):
                raise ValueError(f"Dependency for {name!r} must be a nonempty string: {dep!r}")
            if dep not in seen:
                seen.add(dep)
                deps.append(dep)

        normalized[name] = {"duration": duration, "deps": tuple(deps)}

    # Validate that all dependencies refer to known tasks.
    for name, rec in normalized.items():
        for dep in rec["deps"]:
            if dep not in normalized:
                raise ValueError(f"Unknown dependency {dep!r} for task {name!r}")

    return normalized


def _find_cycle(tasks: dict[str, dict[str, object]]) -> Tuple[str, ...] | None:
    """Find a deterministic cycle in the dependency graph.

    The graph has edges dep -> task (dependency to dependent).
    Returns a tuple representing a directed cycle with the start node repeated,
    or None if no cycle exists.

    Uses iterative DFS with explicit stack to avoid recursion limits.
    """
    n = len(tasks)
    if n == 0:
        return None

    # Build adjacency list: for each task, list of tasks it depends on (incoming edges).
    # We need to traverse from a node to its dependencies to find cycles.
    # Edge dep -> task means dep is a prerequisite of task.
    # To find a cycle, we can do DFS following dependency edges.
    # A cycle exists if during DFS we encounter a node already in the current path.

    # We need deterministic traversal. Sort nodes and their deps lexicographically.
    nodes = sorted(tasks.keys())
    adj: dict[str, list[str]] = {}
    for name in nodes:
        deps = tasks[name]["deps"]
        # Sort deps for deterministic traversal
        adj[name] = sorted(deps)

    WHITE = 0
    GRAY = 1
    BLACK = 2
    color: dict[str, int] = {name: WHITE for name in nodes}

    # For each node, store the parent in the DFS tree to reconstruct the cycle.
    parent: dict[str, str | None] = {name: None for name in nodes}

    for start in nodes:
        if color[start] != WHITE:
            continue

        # Iterative DFS
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = GRAY

        while stack:
            node, idx = stack[-1]
            deps = adj[node]

            if idx < len(deps):
                dep = deps[idx]
                stack[-1] = (node, idx + 1)

                if color[dep] == GRAY:
                    # Found a cycle: reconstruct from dep back to node via parent chain
                    cycle_nodes: list[str] = [node]
                    cur = node
                    while cur != dep:
                        cur = parent[cur]
                        if cur is None:
                            break
                        cycle_nodes.append(cur)
                    cycle_nodes.append(dep)
                    cycle_nodes.reverse()
                    # cycle_nodes now is dep -> ... -> node -> dep? Let's think.
                    # We found edge node -> dep where dep is GRAY (in current path).
                    # The cycle is dep -> ... -> node -> dep.
                    # parent chain from node back to dep gives the path.
                    # cycle_nodes currently: [node, parent[node], ..., dep]
                    # Reverse: [dep, ..., parent[node], node]
                    # Then append dep at end: (dep, ..., node, dep)
                    cycle = tuple(cycle_nodes)
                    return cycle

                elif color[dep] == WHITE:
                    color[dep] = GRAY
                    parent[dep] = node
                    stack.append((dep, 0))
                # BLACK: skip
            else:
                color[node] = BLACK
                stack.pop()

    return None


def _topological_order(tasks: dict[str, dict[str, object]]) -> tuple[str, ...]:
    """Compute lexicographically smallest topological order using heap-based Kahn's algorithm."""
    n = len(tasks)
    if n == 0:
        return ()

    # indegree: number of dependencies each task has
    indegree: dict[str, int] = {name: len(tasks[name]["deps"]) for name in tasks}

    # dependents: for each task, list of tasks that depend on it
    dependents: dict[str, list[str]] = defaultdict(list)
    for name, rec in tasks.items():
        for dep in rec["deps"]:
            dependents[dep].append(name)

    # Initialize heap with all tasks with indegree 0
    heap: list[str] = [name for name in tasks if indegree[name] == 0]
    heapq.heapify(heap)

    order: list[str] = []
    while heap:
        node = heapq.heappop(heap)
        order.append(node)
        for dependent in dependents[node]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(heap, dependent)

    return tuple(order)


def _compute_earliest(tasks: dict[str, dict[str, object]], order: tuple[str, ...]) -> dict[str, int]:
    """Compute earliest start and finish times."""
    earliest_start: dict[str, int] = {}
    earliest_finish: dict[str, int] = {}

    for name in order:
        rec = tasks[name]
        deps = rec["deps"]
        if not deps:
            start = 0
        else:
            start = max(earliest_finish[dep] for dep in deps)
        earliest_start[name] = start
        earliest_finish[name] = start + rec["duration"]

    return earliest_start, earliest_finish


def _compute_latest(tasks: dict[str, dict[str, object]], order: tuple[str, ...], makespan: int) -> dict[str, int]:
    """Compute latest start and finish times."""
    latest_start: dict[str, int] = {}
    latest_finish: dict[str, int] = {}

    # Process in reverse topological order
    for name in reversed(order):
        rec = tasks[name]
        dependents = [n for n in tasks if name in tasks[n]["deps"]]
        if not dependents:
            latest_finish[name] = makespan
        else:
            latest_finish[name] = min(latest_start[dep] for dep in dependents)
        latest_start[name] = latest_finish[name] - rec["duration"]

    return latest_start, latest_finish


def _find_critical_path(tasks: dict[str, dict[str, object]], order: tuple[str, ...],
                        earliest_start: dict[str, int], earliest_finish: dict[str, int],
                        makespan: int) -> tuple[str, ...]:
    """Find the lexicographically smallest source-to-sink critical path.

    A critical path is a path from a source (no deps) to a sink (no dependents)
    where the sum of durations equals the makespan.

    We use dynamic programming over the topological order. For each node, we
    track the lexicographically smallest path from any source to that node
    that achieves the earliest finish time. Then among sinks with earliest_finish
    == makespan, we pick the lexicographically smallest path.

    To avoid enumerating all paths, we store for each node the best path tuple
    leading to it. Since we process in topological order, we can compute this
    incrementally.
    """
    if not order:
        return ()

    # For each node, store the lexicographically smallest path (tuple) from a source
    # to this node that achieves earliest_finish[node].
    best_path: dict[str, tuple[str, ...]] = {}

    for name in order:
        rec = tasks[name]
        deps = rec["deps"]

        if not deps:
            # Source node
            best_path[name] = (name,)
        else:
            # Find the best predecessor path
            candidates: list[tuple[str, ...]] = []
            for dep in deps:
                if earliest_finish[dep] == earliest_start[name]:
                    # dep is a valid predecessor on a critical path to name
                    candidates.append(best_path[dep] + (name,))

            if candidates:
                best_path[name] = min(candidates)
            else:
                # This shouldn't happen in a valid DAG with correct earliest times
                best_path[name] = (name,)

    # Find all sinks (no dependents) with earliest_finish == makespan
    sinks: list[str] = []
    for name in order:
        has_dependents = any(name in tasks[n]["deps"] for n in tasks)
        if not has_dependents and earliest_finish[name] == makespan:
            sinks.append(name)

    if not sinks:
        return ()

    # Among all critical sinks, pick the one with lexicographically smallest path
    best = min(best_path[s] for s in sinks)
    return best


def analyze_build(tasks: Mapping[str, Mapping[str, object]]) -> dict:
    """Analyze a build dependency graph.

    Args:
        tasks: A mapping of task names to records with "duration" and "deps".

    Returns:
        A dict with keys: order, earliest_start, earliest_finish, latest_start,
        latest_finish, slack, makespan, critical_path.

    Raises:
        CycleError: If a cycle is detected.
        ValueError: If input is invalid.
    """
    normalized = _validate_tasks(tasks)

    if not normalized:
        return {
            "order": (),
            "earliest_start": {},
            "earliest_finish": {},
            "latest_start": {},
            "latest_finish": {},
            "slack": {},
            "makespan": 0,
            "critical_path": (),
        }

    # Detect cycles
    cycle = _find_cycle(normalized)
    if cycle is not None:
        raise CycleError(cycle)

    # Topological order
    order = _topological_order(normalized)

    # Earliest times
    earliest_start, earliest_finish = _compute_earliest(normalized, order)

    # Makespan
    makespan = max(earliest_finish.values()) if earliest_finish else 0

    # Latest times
    latest_start, latest_finish = _compute_latest(normalized, order, makespan)

    # Slack
    slack = {name: latest_start[name] - earliest_start[name] for name in normalized}

    # Critical path
    critical_path = _find_critical_path(normalized, order, earliest_start, earliest_finish, makespan)

    return {
        "order": order,
        "earliest_start": earliest_start,
        "earliest_finish": earliest_finish,
        "latest_start": latest_start,
        "latest_finish": latest_finish,
        "slack": slack,
        "makespan": makespan,
        "critical_path": critical_path,
    }
