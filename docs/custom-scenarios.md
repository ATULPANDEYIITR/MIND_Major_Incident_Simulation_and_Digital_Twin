# Custom scenario files

MIND supports custom scenario files in the offline command-line workflow. Built-in catalogue scenarios and the HTTP dashboard remain unchanged; this feature does not create an HTTP scenario-upload endpoint.

## Validate and run

From the repository root:

```bash
python main.py validate-scenario examples/scenarios/notional_water_utility_disruption.json
python main.py simulate --scenario-file examples/scenarios/notional_water_utility_disruption.json --horizon 240
```

The installed command has the same interface:

```bash
mind validate-scenario path/to/scenario.json
mind simulate --scenario-file path/to/scenario.json --response-delay 30 --response-units 3
```

A successful validation prints a normalized JSON representation of the scenario. A successful simulation prints the standard MIND simulation result. Invalid paths, malformed documents, unsupported fields, invalid values, unknown dependency references, and cyclic graphs produce a CLI validation error and a non-zero exit code.

## Document format

The top-level object has exactly two fields:

| Field | Type | Required | Description |
|---|---|---|---|
| `schema_version` | integer | yes | Must be `1`. Boolean values are not accepted. |
| `scenario` | object | yes | Scenario definition described below. |

The `scenario` object has these required fields:

| Field | Type | Constraints |
|---|---|---|
| `scenario_id` | string | 2–48 lowercase letters, digits, underscore, or hyphen; begins with a letter or digit. |
| `name` | string | 1–100 characters after trimming whitespace. |
| `incident_type` | string | 1–40 characters after trimming whitespace. |
| `description` | string | 1–500 characters after trimming whitespace. |
| `base_intensity` | number | 0.05–1.00, finite. |
| `exposed_population` | integer | 0–1,000,000; booleans are not integers for this field. |
| `assets` | array | 1–50 asset objects. |

Each asset object requires `asset_id`, `name`, `category`, `criticality`, `exposure`, and `vulnerability`. The optional `depends_on` field is an array of asset IDs and defaults to an empty array.

- Asset IDs use the same identifier rule as `scenario_id`.
- Asset names are limited to 1–80 characters; categories to 1–40 characters.
- Criticality, exposure, and vulnerability are finite numbers in `[0, 1]`.
- Asset IDs must be unique. Every dependency must refer to an asset in the same scenario.
- Self-dependencies and cycles are rejected. The graph must be a directed acyclic graph (DAG).
- Unknown fields are rejected at every object level. Duplicate JSON keys and non-finite JSON numbers are rejected.
- The loader reads at most 64 KiB and requires UTF-8 JSON.

See [the complete example](../examples/scenarios/notional_water_utility_disruption.json).

## Safe-use boundary

The example values are fictional and are included only to demonstrate the file format. Custom scenarios remain normalized exercise assumptions, not calibrated site data. Do not put personal data, exact sensitive infrastructure layouts, confidential facility information, or real-time incident details into scenario files. Outputs are not forecasts, risk certifications, resource allocations, or instructions for live emergency response.
