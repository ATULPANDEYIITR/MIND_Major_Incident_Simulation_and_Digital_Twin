# Dependency graph analysis

MIND exposes a structural dependency analysis for built-in and custom scenarios through the command line:

```bash
python main.py analyze --scenario industrial_fire
python main.py analyze --scenario-file examples/scenarios/notional_water_utility_disruption.json
```

The command reports node and edge counts, maximum dependency depth, source assets (assets with no dependencies), terminal assets (assets with no direct dependants), and per-asset topology measures.

## Definitions

The graph is interpreted in the direction **dependency → dependant**. For an asset:

- **Direct dependencies** are the assets listed in its `depends_on` field.
- **Direct dependants** are assets that list this asset as a dependency.
- **Downstream dependants** are all unique assets reachable by following dependant edges.
- **Dependency depth** is the longest dependency chain ending at the asset; an asset with no dependencies has depth zero.
- **Bottleneck candidate** is a structural flag for an asset with at least two direct dependants. It is not proof that a real-world service is a single point of failure.
- **Structural attention index** is `criticality × exposure × vulnerability × (1 + downstream_dependants / max(1, node_count - 1)) × 100`. It is a transparent graph descriptor used to order the report, not a probability, calibrated risk score, or operational priority.

The graph is validated as a directed acyclic graph when a scenario is created or loaded. The analysis uses a topological traversal and computes unique downstream reachability. The current domain limit of 50 assets bounds the work.

## Interpretation boundary

The report describes only the topology and normalized assumptions entered in a notional exercise. It does not establish real infrastructure connectivity, service criticality, failure likelihood, blast radius, recovery order, or emergency action. Validate scenario assumptions with approved sources before using them in a facilitated tabletop exercise.
