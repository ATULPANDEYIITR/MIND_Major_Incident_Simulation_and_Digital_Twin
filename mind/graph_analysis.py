"""Structural dependency diagnostics for scenario asset graphs."""
from __future__ import annotations

from collections import deque

from .models import Scenario


def analyze_dependency_graph(scenario: Scenario) -> dict:
    """Describe graph topology without producing operational response advice.

    Edges are interpreted from a dependency to the asset that depends on it.
    The returned attention index is a transparent structural descriptor, not
    a calibrated risk score or a recommended response priority.
    """
    assets_by_id = {asset.asset_id: asset for asset in scenario.assets}
    dependants: dict[str, list[str]] = {asset_id: [] for asset_id in assets_by_id}
    remaining_dependencies = {
        asset.asset_id: len(asset.depends_on) for asset in scenario.assets
    }

    for asset in scenario.assets:
        for dependency in asset.depends_on:
            dependants[dependency].append(asset.asset_id)

    queue = deque(
        asset.asset_id
        for asset in scenario.assets
        if remaining_dependencies[asset.asset_id] == 0
    )
    topological_order = []
    while queue:
        asset_id = queue.popleft()
        topological_order.append(asset_id)
        for dependant_id in dependants[asset_id]:
            remaining_dependencies[dependant_id] -= 1
            if remaining_dependencies[dependant_id] == 0:
                queue.append(dependant_id)

    if len(topological_order) != len(assets_by_id):
        raise ValueError("scenario dependency graph must be acyclic")

    dependency_depth: dict[str, int] = {}
    for asset_id in topological_order:
        dependencies = assets_by_id[asset_id].depends_on
        dependency_depth[asset_id] = max(
            (dependency_depth[item] + 1 for item in dependencies),
            default=0,
        )

    downstream: dict[str, set[str]] = {}
    for asset_id in assets_by_id:
        visited: set[str] = set()
        pending = list(dependants[asset_id])
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            pending.extend(dependants[current])
        downstream[asset_id] = visited

    denominator = max(1, len(assets_by_id) - 1)
    asset_metrics = []
    for asset_id, asset in assets_by_id.items():
        downstream_count = len(downstream[asset_id])
        direct_dependant_count = len(dependants[asset_id])
        topology_factor = 1.0 + downstream_count / denominator
        attention_index = (
            asset.criticality
            * asset.exposure
            * asset.vulnerability
            * topology_factor
            * 100.0
        )
        asset_metrics.append(
            {
                "asset_id": asset_id,
                "name": asset.name,
                "direct_dependency_count": len(asset.depends_on),
                "direct_dependant_count": direct_dependant_count,
                "downstream_dependant_count": downstream_count,
                "dependency_depth": dependency_depth[asset_id],
                "is_bottleneck_candidate": direct_dependant_count >= 2,
                "structural_attention_index": round(attention_index, 2),
            }
        )

    asset_metrics.sort(
        key=lambda item: (
            -item["structural_attention_index"],
            item["asset_id"],
        )
    )
    source_assets = [
        asset.asset_id for asset in scenario.assets if not asset.depends_on
    ]
    terminal_assets = [
        asset.asset_id for asset in scenario.assets if not dependants[asset.asset_id]
    ]
    bottleneck_candidates = [
        item["asset_id"] for item in asset_metrics if item["is_bottleneck_candidate"]
    ]

    return {
        "scenario_id": scenario.scenario_id,
        "scenario_name": scenario.name,
        "summary": {
            "node_count": len(assets_by_id),
            "dependency_edge_count": sum(len(asset.depends_on) for asset in scenario.assets),
            "maximum_dependency_depth": max(dependency_depth.values(), default=0),
            "source_asset_ids": source_assets,
            "terminal_asset_ids": terminal_assets,
            "bottleneck_candidate_ids": sorted(bottleneck_candidates),
        },
        "assets": asset_metrics,
        "method_notice": (
            "Structural exercise diagnostics only. The attention index and "
            "bottleneck flags are not calibrated risk measures, proof of a "
            "real-world single point of failure, or operational response advice."
        ),
    }
