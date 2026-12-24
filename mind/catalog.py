"""Built-in, generic scenarios for facilitated incident exercises."""
from .models import Asset, Scenario

SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        scenario_id="industrial_fire",
        name="Industrial site fire",
        incident_type="Fire / operations",
        description="A notional facility fire exercise focused on operational continuity and dependent services.",
        base_intensity=0.78,
        exposed_population=420,
        assets=(
            Asset("power", "Site power", "Utilities", 0.95, 0.82, 0.72),
            Asset("control", "Control and monitoring", "Operations", 0.98, 0.74, 0.68, ("power",)),
            Asset("production", "Production area", "Operations", 0.86, 0.88, 0.78, ("power", "control")),
            Asset("logistics", "Dispatch and logistics", "Supply chain", 0.62, 0.66, 0.58, ("production",)),
            Asset("support", "Site support services", "Services", 0.54, 0.58, 0.52, ("power",)),
        ),
    ),
    Scenario(
        scenario_id="urban_flooding",
        name="Urban flood disruption",
        incident_type="Severe weather / flooding",
        description="A city-scale exercise exploring transport, utility, and community-service dependencies during flooding.",
        base_intensity=0.68,
        exposed_population=8_500,
        assets=(
            Asset("drainage", "Drainage network", "Utilities", 0.90, 0.92, 0.78),
            Asset("power", "Local power distribution", "Utilities", 0.94, 0.76, 0.72, ("drainage",)),
            Asset("roads", "Primary road access", "Transport", 0.82, 0.94, 0.76, ("drainage",)),
            Asset("health", "Community health services", "Public services", 1.00, 0.64, 0.58, ("power", "roads")),
            Asset("water", "Water and sanitation", "Utilities", 0.96, 0.78, 0.68, ("power", "roads")),
        ),
    ),
    Scenario(
        scenario_id="utility_outage",
        name="Regional utility outage",
        incident_type="Infrastructure / outage",
        description="A regional service outage exercise focused on cascading dependencies and recovery sequencing.",
        base_intensity=0.61,
        exposed_population=12_000,
        assets=(
            Asset("grid", "Electricity supply", "Utilities", 1.00, 0.94, 0.82),
            Asset("telecom", "Telecommunications", "Communications", 0.92, 0.80, 0.72, ("grid",)),
            Asset("water", "Water pumping", "Utilities", 0.96, 0.78, 0.74, ("grid",)),
            Asset("transport", "Transport systems", "Transport", 0.78, 0.66, 0.62, ("grid", "telecom")),
            Asset("services", "Essential public services", "Public services", 1.00, 0.72, 0.68, ("grid", "telecom", "water")),
        ),
    ),
)

SCENARIO_BY_ID = {scenario.scenario_id: scenario for scenario in SCENARIOS}


def get_scenario(scenario_id: str) -> Scenario:
    try:
        return SCENARIO_BY_ID[scenario_id]
    except KeyError as exc:
        raise KeyError(f"unknown scenario: {scenario_id}") from exc
