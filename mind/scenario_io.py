"""Strict JSON scenario loading for custom offline exercises."""
from __future__ import annotations

import json
from pathlib import Path

from .models import Asset, Scenario

SCENARIO_SCHEMA_VERSION = 1
MAX_SCENARIO_FILE_BYTES = 64 * 1024
_SCENARIO_FIELDS = {
    "scenario_id",
    "name",
    "incident_type",
    "description",
    "base_intensity",
    "exposed_population",
    "assets",
}
_ASSET_FIELDS = {
    "asset_id",
    "name",
    "category",
    "criticality",
    "exposure",
    "vulnerability",
    "depends_on",
}


class ScenarioDocumentError(ValueError):
    """Raised when a custom scenario document is malformed or unsafe to load."""


def _object_without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioDocumentError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_non_finite(value: str):
    raise ScenarioDocumentError(f"non-finite JSON number is not allowed: {value}")


def _require_object(value: object, name: str) -> dict:
    if not isinstance(value, dict):
        raise ScenarioDocumentError(f"{name} must be a JSON object")
    return value


def _check_fields(value: dict, required: set[str], allowed: set[str], name: str) -> None:
    missing = required - value.keys()
    unknown = value.keys() - allowed
    if missing:
        raise ScenarioDocumentError(f"{name} is missing required fields: {', '.join(sorted(missing))}")
    if unknown:
        raise ScenarioDocumentError(f"{name} has unsupported fields: {', '.join(sorted(unknown))}")


def _require_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScenarioDocumentError(f"{name} must be a non-empty string")
    return value


def parse_scenario_document(document: str) -> Scenario:
    """Parse and validate a version-1 scenario document into immutable domain types."""
    if not isinstance(document, str):
        raise ScenarioDocumentError("scenario document must be text")
    try:
        encoded = document.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ScenarioDocumentError("scenario document must be valid UTF-8 text") from exc
    if len(encoded) > MAX_SCENARIO_FILE_BYTES:
        raise ScenarioDocumentError(
            f"scenario document must not exceed {MAX_SCENARIO_FILE_BYTES} bytes"
        )

    try:
        payload = json.loads(
            document,
            object_pairs_hook=_object_without_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except ScenarioDocumentError:
        raise
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ScenarioDocumentError("scenario document is not valid JSON") from exc

    root = _require_object(payload, "document")
    _check_fields(root, {"schema_version", "scenario"}, {"schema_version", "scenario"}, "document")
    version = root["schema_version"]
    if isinstance(version, bool) or not isinstance(version, int) or version != SCENARIO_SCHEMA_VERSION:
        raise ScenarioDocumentError(
            f"schema_version must be {SCENARIO_SCHEMA_VERSION}"
        )

    scenario_data = _require_object(root["scenario"], "scenario")
    _check_fields(scenario_data, _SCENARIO_FIELDS, _SCENARIO_FIELDS, "scenario")

    raw_assets = scenario_data["assets"]
    if not isinstance(raw_assets, list) or not 1 <= len(raw_assets) <= 50:
        raise ScenarioDocumentError("scenario.assets must contain between 1 and 50 assets")

    assets = []
    for index, raw_asset in enumerate(raw_assets):
        asset_data = _require_object(raw_asset, f"scenario.assets[{index}]")
        required = _ASSET_FIELDS - {"depends_on"}
        _check_fields(
            asset_data,
            required,
            _ASSET_FIELDS,
            f"scenario.assets[{index}]",
        )
        for field in ("asset_id", "name", "category"):
            _require_text(asset_data[field], f"scenario.assets[{index}].{field}")
        dependencies = asset_data.get("depends_on", [])
        if not isinstance(dependencies, list):
            raise ScenarioDocumentError(
                f"scenario.assets[{index}].depends_on must be an array of strings"
            )
        if any(not isinstance(item, str) for item in dependencies):
            raise ScenarioDocumentError(
                f"scenario.assets[{index}].depends_on must be an array of strings"
            )
        try:
            assets.append(
                Asset(
                    asset_id=asset_data["asset_id"],
                    name=asset_data["name"],
                    category=asset_data["category"],
                    criticality=asset_data["criticality"],
                    exposure=asset_data["exposure"],
                    vulnerability=asset_data["vulnerability"],
                    depends_on=tuple(dependencies),
                )
            )
        except (AttributeError, TypeError, ValueError) as exc:
            raise ScenarioDocumentError(
                f"scenario.assets[{index}] is invalid: {exc}"
            ) from exc

    for field in ("scenario_id", "name", "incident_type", "description"):
        _require_text(scenario_data[field], f"scenario.{field}")

    try:
        return Scenario(
            scenario_id=scenario_data["scenario_id"],
            name=scenario_data["name"],
            incident_type=scenario_data["incident_type"],
            description=scenario_data["description"],
            base_intensity=scenario_data["base_intensity"],
            exposed_population=scenario_data["exposed_population"],
            assets=tuple(assets),
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise ScenarioDocumentError(f"scenario is invalid: {exc}") from exc


def load_scenario_file(path: str | Path) -> Scenario:
    """Load a bounded UTF-8 JSON scenario file from the local filesystem."""
    scenario_path = Path(path)
    try:
        with scenario_path.open("rb") as handle:
            raw = handle.read(MAX_SCENARIO_FILE_BYTES + 1)
    except OSError as exc:
        raise ScenarioDocumentError(f"cannot read scenario file: {exc}") from exc
    if len(raw) > MAX_SCENARIO_FILE_BYTES:
        raise ScenarioDocumentError(
            f"scenario file must not exceed {MAX_SCENARIO_FILE_BYTES} bytes"
        )
    try:
        document = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ScenarioDocumentError("scenario file must use UTF-8 encoding") from exc
    return parse_scenario_document(document)
