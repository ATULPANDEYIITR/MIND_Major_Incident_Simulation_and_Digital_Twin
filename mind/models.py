"""Domain models and strict validation for MIND simulations."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re

_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")


def _bounded_number(name: str, value: object, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    result = float(value)
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise ValueError(f"{name} must be between {minimum:g} and {maximum:g}")
    return result


def _bounded_integer(name: str, value: object, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def validate_identifier(name: str, value: object) -> str:
    if not isinstance(value, str) or not _ID_PATTERN.fullmatch(value):
        raise ValueError(f"{name} must be a 2-48 character lowercase identifier")
    return value


@dataclass(frozen=True)
class Asset:
    asset_id: str
    name: str
    category: str
    criticality: float
    exposure: float
    vulnerability: float
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        validate_identifier("asset_id", self.asset_id)
        if not self.name.strip() or len(self.name) > 80:
            raise ValueError("asset name must contain 1-80 characters")
        if not self.category.strip() or len(self.category) > 40:
            raise ValueError("asset category must contain 1-40 characters")
        _bounded_number("criticality", self.criticality, 0.0, 1.0)
        _bounded_number("exposure", self.exposure, 0.0, 1.0)
        _bounded_number("vulnerability", self.vulnerability, 0.0, 1.0)
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError(f"asset {self.asset_id} has duplicate dependencies")
        for dependency in self.depends_on:
            validate_identifier("dependency id", dependency)


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    name: str
    incident_type: str
    description: str
    base_intensity: float
    exposed_population: int
    assets: tuple[Asset, ...]

    def __post_init__(self) -> None:
        validate_identifier("scenario_id", self.scenario_id)
        if not self.name.strip() or len(self.name) > 100:
            raise ValueError("scenario name must contain 1-100 characters")
        if not self.incident_type.strip() or len(self.incident_type) > 40:
            raise ValueError("incident_type must contain 1-40 characters")
        if not self.description.strip() or len(self.description) > 500:
            raise ValueError("description must contain 1-500 characters")
        _bounded_number("base_intensity", self.base_intensity, 0.05, 1.0)
        _bounded_integer("exposed_population", self.exposed_population, 0, 1_000_000)
        if not self.assets or len(self.assets) > 50:
            raise ValueError("scenario must contain between 1 and 50 assets")
        ids = [asset.asset_id for asset in self.assets]
        if len(set(ids)) != len(ids):
            raise ValueError("asset identifiers must be unique within a scenario")
        known = set(ids)
        for asset in self.assets:
            missing = set(asset.depends_on) - known
            if missing:
                raise ValueError(f"asset {asset.asset_id} references unknown dependencies: {', '.join(sorted(missing))}")
            if asset.asset_id in asset.depends_on:
                raise ValueError(f"asset {asset.asset_id} cannot depend on itself")
        self._validate_acyclic()

    def _validate_acyclic(self) -> None:
        graph = {asset.asset_id: asset.depends_on for asset in self.assets}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(asset_id: str) -> None:
            if asset_id in visiting:
                raise ValueError("asset dependency graph must not contain cycles")
            if asset_id in visited:
                return
            visiting.add(asset_id)
            for dependency in graph[asset_id]:
                visit(dependency)
            visiting.remove(asset_id)
            visited.add(asset_id)

        for asset_id in graph:
            visit(asset_id)


@dataclass(frozen=True)
class SimulationParameters:
    response_delay_minutes: int = 30
    response_units: int = 3
    intensity_multiplier: float = 1.0
    horizon_minutes: int = 240

    def __post_init__(self) -> None:
        _bounded_integer("response_delay_minutes", self.response_delay_minutes, 0, 180)
        _bounded_integer("response_units", self.response_units, 0, 20)
        _bounded_number("intensity_multiplier", self.intensity_multiplier, 0.5, 1.5)
        horizon = _bounded_integer("horizon_minutes", self.horizon_minutes, 60, 720)
        if horizon % 15:
            raise ValueError("horizon_minutes must be a multiple of 15")


def scenario_to_dict(scenario: Scenario, *, include_description: bool = True) -> dict:
    result = {
        "scenario_id": scenario.scenario_id,
        "name": scenario.name,
        "incident_type": scenario.incident_type,
        "base_intensity": scenario.base_intensity,
        "exposed_population": scenario.exposed_population,
        "asset_count": len(scenario.assets),
        "assets": [
            {
                "asset_id": asset.asset_id,
                "name": asset.name,
                "category": asset.category,
                "criticality": asset.criticality,
                "exposure": asset.exposure,
                "vulnerability": asset.vulnerability,
                "depends_on": list(asset.depends_on),
            }
            for asset in scenario.assets
        ],
    }
    if include_description:
        result["description"] = scenario.description
    return result
