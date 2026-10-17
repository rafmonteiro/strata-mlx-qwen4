"""Independent checks written before the model answer. Small-DAG oracle enumerates paths, not its algorithm."""

from collections import UserDict
from copy import deepcopy
import importlib.util
from itertools import permutations
from pathlib import Path
import random

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "results/e51_generated_build_graph.py"
spec = importlib.util.spec_from_file_location("generated_build_graph", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
analyze_build, CycleError = module.analyze_build, module.CycleError
KEYS = {"order", "earliest_start", "earliest_finish", "latest_start", "latest_finish", "slack", "makespan", "critical_path"}


def task(duration, deps=()):
    return {"duration": duration, "deps": list(deps)}


def oracle(tasks):
    """Exhaustive small-graph oracle: all topological permutations and all directed paths."""
    names = sorted(tasks)
    valid = []
    for order in permutations(names):
        pos = {name: i for i, name in enumerate(order)}
        if all(pos[d] < pos[n] for n in names for d in tasks[n]["deps"]):
            valid.append(order)
    successors = {n: [m for m in names if n in tasks[m]["deps"]] for n in names}

    def paths(n):
        if not successors[n]:
            return [(n,)]
        return [(n,) + p for m in successors[n] for p in paths(m)]

    all_paths = [p for n in names if not tasks[n]["deps"] for p in paths(n)]
    weight = lambda p: sum(tasks[n]["duration"] for n in p)
    makespan = max(map(weight, all_paths), default=0)
    es, ls = {}, {}
    for n in names:
        prefixes = [p[:p.index(n)] for p in all_paths if n in p]
        suffixes = [p[p.index(n):] for p in all_paths if n in p]
        es[n] = max(map(weight, prefixes), default=0)
        ls[n] = makespan - max(map(weight, suffixes), default=0)
    return {"order": min(valid), "earliest_start": es,
            "earliest_finish": {n: es[n] + tasks[n]["duration"] for n in names},
            "latest_start": ls, "latest_finish": {n: ls[n] + tasks[n]["duration"] for n in names},
            "slack": {n: ls[n] - es[n] for n in names}, "makespan": makespan,
            "critical_path": min((p for p in all_paths if weight(p) == makespan), default=())}


def check(tasks):
    before = deepcopy(tasks)
    actual = analyze_build(tasks)
    assert set(actual) == KEYS
    assert actual == oracle(tasks)
    assert isinstance(actual["order"], tuple)
    assert isinstance(actual["critical_path"], tuple)
    assert all(type(v) is int for key in KEYS - {"order", "critical_path", "makespan"} for v in actual[key].values())
    assert tasks == before


@pytest.mark.parametrize("tasks", [
    {}, {"a": task(0)}, {"a": task(8)},
    {"a": task(2), "b": task(3, ["a"]), "c": task(1, ["a"]), "d": task(2, ["b", "c"])},
    {"z": task(0), "a": task(0, ["z"]), "b": task(0, ["z"]), "c": task(0, ["a", "b"])},
    {"a": task(2), "z": task(1), "b": task(0, ["a"]), "c": task(0, ["b"])},
    {"a": task(0), "b": task(0, ["a"]), "c": task(3, ["a", "b"])},
    {"a": task(3), "b": task(3), "c": task(0, ["a", "b"])},
    {"a": task(1, ["z"]), "b": task(1), "z": task(1)},
    {"a": task(10**30), "b": task(10**30, ["a"]), "c": task(0)},
])
def test_handwritten_dags(tasks):
    check(tasks)


@pytest.mark.parametrize("seed", range(80))
def test_random_small_dags(seed):
    rng = random.Random(seed)
    names = list("abcdef")
    rng.shuffle(names)
    tasks = {n: task(rng.randrange(5), [d for d in names[:i] if rng.random() < 0.35])
             for i, n in enumerate(names)}
    check(tasks)


@pytest.mark.parametrize("bad", [
    None, [], [("a", task(1))], 3,
    {"": task(1)}, {2: task(1)}, {"a": []}, {"a": None},
    {"a": {"duration": 1}}, {"a": {"deps": []}},
    {"a": {"duration": 1, "deps": [], "extra": 1}},
    {"a": task(-1)}, {"a": task(True)}, {"a": task(1.5)}, {"a": task("1")},
    {"a": {"duration": 1, "deps": None}}, {"a": {"duration": 1, "deps": 4}},
    {"a": {"duration": 1, "deps": "a"}}, {"a": {"duration": 1, "deps": b"a"}},
    {"a": task(1, ["missing"])}, {"a": task(1, [3])}, {"a": task(1, [""])},
])
def test_invalid_input_raises_value_error(bad):
    with pytest.raises(ValueError):
        analyze_build(bad)


def test_generators_duplicates_sets_and_mappings():
    data = UserDict({"a": UserDict(task(2)), "b": {"duration": 1, "deps": (x for x in ["a", "a"])},
                     "c": {"duration": 3, "deps": {"a"}}})
    assert analyze_build(data) == oracle({"a": task(2), "b": task(1, ["a"]), "c": task(3, ["a"])})


def assert_cycle(tasks):
    with pytest.raises(CycleError) as caught:
        analyze_build(tasks)
    witness = caught.value.cycle
    assert isinstance(caught.value, ValueError)
    assert isinstance(witness, tuple) and len(witness) >= 2 and witness[0] == witness[-1]
    assert len(set(witness[:-1])) == len(witness) - 1
    assert all(a in tasks[b]["deps"] for a, b in zip(witness, witness[1:]))
    return witness


def test_self_cycle():
    assert assert_cycle({"a": task(0, ["a"])}) == ("a", "a")


def test_real_oriented_cycle_not_blocked_descendants():
    assert_cycle({"a": task(1, ["c"]), "b": task(1, ["a"]), "c": task(1, ["b"]),
                  "d": task(1, ["c"]), "e": task(1)})


def test_cycle_witness_is_deterministic():
    data = {"a": task(1, ["b", "c"]), "b": task(1, ["a"]), "c": task(1, ["a"]), "d": task(1, ["b"])}
    expected = assert_cycle(data)
    for seed in range(15):
        rng = random.Random(seed)
        items = list(data.items())
        rng.shuffle(items)
        shuffled = {}
        for n, record in items:
            deps = list(record["deps"])
            rng.shuffle(deps)
            shuffled[n] = task(record["duration"], deps)
        assert assert_cycle(shuffled) == expected


def test_deep_chain_without_recursion():
    names = [f"n{i:04d}" for i in range(2000)]
    data = {n: task(1, [names[i - 1]] if i else []) for i, n in enumerate(names)}
    result = analyze_build(data)
    assert result["order"] == tuple(names)
    assert result["critical_path"] == tuple(names)
    assert result["makespan"] == 2000
    assert result["earliest_start"][names[-1]] == 1999
    assert all(s == 0 for s in result["slack"].values())


def test_deep_cycle_without_recursion():
    names = [f"n{i:04d}" for i in range(1500)]
    witness = assert_cycle({n: task(1, [names[i - 1]]) for i, n in enumerate(names)})
    assert len(witness) == 1501


def test_branching_dag_without_path_enumeration():
    data = {}
    for level in range(50):
        prev = [f"{level-1:02d}{side}" for side in "ab"] if level else []
        for side in "ab":
            data[f"{level:02d}{side}"] = task(1, prev)
    result = analyze_build(data)
    assert result["makespan"] == 50
    assert result["critical_path"] == tuple(f"{level:02d}a" for level in range(50))
