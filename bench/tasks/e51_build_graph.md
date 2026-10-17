Implement a robust build-dependency planner as one Python 3.12 module using only the standard library.
Return ONLY the complete implementation in a single python code fence, without tests or explanatory prose.
Do not use placeholders. The public API must be:

class CycleError(ValueError):
    # .cycle is a tuple of task names, closed: first == last

def analyze_build(tasks):
    ...

Input tasks is a Mapping of nonempty string names to Mapping records. Each record must have exactly the keys
"duration" and "deps". Duration is a nonnegative integer (bool is invalid). deps is a finite iterable of
nonempty strings; strings/bytes alone are invalid. Accept tuples, lists, sets and one-shot generators.
Repeated dependencies count once. An unknown dependency is invalid. Do not mutate any input record or list.
For any invalid input described here raise ValueError, not TypeError, KeyError or another exception.
Task records and the outer container must be Mappings; do not silently convert other inputs to dicts.

A dependency d of task n means the directed edge d -> n. Unlimited parallel workers are available, and a task
can start only when all its dependencies finish. Detect cycles and raise CycleError. Its .cycle must describe
a real directed cycle in this dependency-to-dependent orientation, with the starting node repeated at the end.
The witness must be deterministic for the same graph, independent of input insertion or dependency ordering.
A self-cycle is (name, name). Do not merely report all nodes blocked by a cycle.

For a DAG return a dict with exactly these keys:
"order": tuple of task names, the lexicographically smallest valid topological order. At every step choose
         the smallest currently available name, not just a pre-sorted DFS traversal.
"earliest_start": dict name -> earliest possible start time.
"earliest_finish": dict name -> earliest possible finish time.
"latest_start": dict name -> latest start that still allows all tasks to finish by the global makespan.
"latest_finish": dict name -> latest finish under that same deadline.
"slack": dict name -> latest_start minus earliest_start.
"makespan": minimum possible finish time for the entire build, 0 for an empty graph.
"critical_path": tuple of names describing a SOURCE-TO-SINK path whose sum of durations equals makespan;
                 among all such paths choose the lexicographically smallest entire tuple, using Python's
                 tuple ordering. For an empty graph use (). A source has no dependencies and a sink has no
                 dependents. Zero durations are legal: do not stop a path early at an internal zero-duration
                 node, and do not assume arbitrary predecessor tie-breaking yields the right global tuple.

For the empty graph all timing dicts and order are empty. Disconnected components and tasks of duration zero
must work. A noncritical sink can finish later than its earliest_finish, up to global makespan.
Use integer arithmetic. Process deep graphs without Python recursion: tests include chains and cycles longer
than the recursion limit. Use an adjacency-list graph and heap-based Kahn ordering, plus forward/reverse DAG
passes; do not enumerate every source-to-sink path. Cycle finding must also be iterative and deterministic.
Critical-path selection may store path tuples if needed, but avoid enumerating all paths in a branching DAG.

Example:
{"a":{"duration":2,"deps":[]}, "b":{"duration":3,"deps":["a"]},
 "c":{"duration":1,"deps":["a"]}, "d":{"duration":2,"deps":["b","c"]}}
has order ("a","b","c","d"), makespan 7, critical_path ("a","b","d"),
earliest_start {"a":0,"b":2,"c":2,"d":5}, and slack {"a":0,"b":0,"c":2,"d":0}.

Write readable, well-structured code with type hints and brief docstrings. The implementation will be run
against independent hand-written and randomized tests; produce the complete module now.
