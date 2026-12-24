"""Deterministic, explainable scenario simulation engine."""
from __future__ import annotations

from .models import Scenario, SimulationParameters

ENGINE_VERSION = "1.0.0"
TIME_STEP_MINUTES = 15


def _clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def _dependency_order(scenario: Scenario):
    """Return assets with dependencies before their dependants."""
    by_id = {asset.asset_id: asset for asset in scenario.assets}
    visited: set[str] = set()
    ordered = []

    def visit(asset_id: str) -> None:
        if asset_id in visited:
            return
        for dependency in by_id[asset_id].depends_on:
            visit(dependency)
        visited.add(asset_id)
        ordered.append(by_id[asset_id])

    for asset in scenario.assets:
        visit(asset.asset_id)
    return ordered


def _severity(score: float) -> str:
    if score < 20:
        return "Low"
    if score < 40:
        return "Guarded"
    if score < 60:
        return "Elevated"
    if score < 80:
        return "High"
    return "Critical"


def run_simulation(scenario: Scenario, parameters: SimulationParameters) -> dict:
    """Run one reproducible what-if exercise and return JSON-ready results."""
    ordered_assets = _dependency_order(scenario)
    weights = {asset.asset_id: max(asset.criticality, 0.05) for asset in ordered_assets}
    total_weight = sum(weights.values())
    prior_state = {asset.asset_id: 0.0 for asset in ordered_assets}
    peak_state = {asset.asset_id: 0.0 for asset in ordered_assets}
    timeline: list[dict] = []
    peak_score = 0.0
    peak_population = 0
    peak_impacted_assets = 0
    recovery_minutes: int | None = None

    for minute in range(0, parameters.horizon_minutes + TIME_STEP_MINUTES, TIME_STEP_MINUTES):
        elapsed_response = max(0, minute - parameters.response_delay_minutes)
        response_ramp = min(1.0, elapsed_response / 90.0)
        mitigation = min(0.80, parameters.response_units * 0.045 * response_ramp)
        natural_attenuation = min(0.12, minute * 0.00025)
        pressure = _clamp(
            scenario.base_intensity * parameters.intensity_multiplier * (1.0 - mitigation) - natural_attenuation,
            0.0,
            1.5,
        )

        current_state: dict[str, float] = {}
        for asset in ordered_assets:
            direct_impact = _clamp(pressure * asset.exposure * asset.vulnerability)
            dependency_impact = max((current_state[item] for item in asset.depends_on), default=0.0)
            blended_impact = _clamp(direct_impact * 0.78 + dependency_impact * 0.22)
            previous = prior_state[asset.asset_id]
            if blended_impact < previous:
                state = max(blended_impact, previous - 0.035)
            else:
                state = blended_impact
            current_state[asset.asset_id] = _clamp(state)
            peak_state[asset.asset_id] = max(peak_state[asset.asset_id], current_state[asset.asset_id])

        weighted_impact = sum(current_state[key] * weights[key] for key in current_state) / total_weight
        risk_score = round(weighted_impact * 100.0, 1)
        impacted_assets = sum(value >= 0.25 for value in current_state.values())
        population_fraction = _clamp(pressure * 0.35 + weighted_impact * 0.65)
        population_at_risk = round(scenario.exposed_population * population_fraction)
        peak_score = max(peak_score, risk_score)
        peak_population = max(peak_population, population_at_risk)
        peak_impacted_assets = max(peak_impacted_assets, impacted_assets)
        if recovery_minutes is None and minute > 0 and weighted_impact <= 0.10:
            recovery_minutes = minute

        timeline.append({
            "minute": minute,
            "pressure": round(pressure, 3),
            "risk_score": risk_score,
            "impacted_assets": impacted_assets,
            "population_at_risk": population_at_risk,
        })
        prior_state = current_state

    asset_results = []
    for asset in ordered_assets:
        maximum = round(peak_state[asset.asset_id] * 100.0, 1)
        if maximum >= 60:
            status = "Severely impacted"
        elif maximum >= 30:
            status = "Impacted"
        elif maximum >= 10:
            status = "Exposed"
        else:
            status = "Limited impact"
        asset_results.append({
            "asset_id": asset.asset_id,
            "name": asset.name,
            "category": asset.category,
            "criticality": asset.criticality,
            "peak_impact": maximum,
            "status": status,
            "depends_on": list(asset.depends_on),
        })
    asset_results.sort(key=lambda item: (item["peak_impact"] * item["criticality"]), reverse=True)

    return {
        "engine_version": ENGINE_VERSION,
        "scenario_id": scenario.scenario_id,
        "scenario_name": scenario.name,
        "parameters": {
            "response_delay_minutes": parameters.response_delay_minutes,
            "response_units": parameters.response_units,
            "intensity_multiplier": parameters.intensity_multiplier,
            "horizon_minutes": parameters.horizon_minutes,
            "time_step_minutes": TIME_STEP_MINUTES,
        },
        "summary": {
            "peak_risk_score": round(peak_score, 1),
            "severity": _severity(peak_score),
            "peak_population_at_risk": peak_population,
            "peak_impacted_assets": peak_impacted_assets,
            "asset_count": len(asset_results),
            "recovery_minutes": recovery_minutes,
            "horizon_minutes": parameters.horizon_minutes,
        },
        "timeline": timeline,
        "asset_results": asset_results,
        "model_notice": "Illustrative exercise output only; not a real-world forecast or operational safety decision.",
    }
