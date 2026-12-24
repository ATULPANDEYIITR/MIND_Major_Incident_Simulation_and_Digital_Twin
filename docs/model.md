# Simulation model and assumptions

## Purpose

The engine supports repeatable tabletop exercises and comparative planning. It provides a simplified, deterministic digital-twin abstraction of a scenario's dependent assets. It is not calibrated against a real site, validated for life-safety use, or intended to predict casualties, physical damage, plume movement, structural behavior, or incident outcomes.

## Scenario graph

Each scenario defines:
- a normalized initial incident intensity;
- an illustrative exposed-population count;
- asset nodes with criticality, exposure, and vulnerability values;
- directed dependencies indicating that an asset relies on another asset.

All normalized attributes are constrained to `[0, 1]`. Dependency references must point to assets in the same scenario. The graph must be acyclic so propagation order is unambiguous.

## Time-step calculation

The engine evaluates a fixed 15-minute time step over a bounded horizon. Response units begin contributing after the configured response delay. Their simplified mitigation contribution ramps over time and is capped. Each asset's direct impact is calculated from incident pressure, exposure, and vulnerability. A bounded contribution from impacted dependencies is then added. Recovery reduces asset impact after pressure falls.

The scenario risk score is the criticality-weighted mean peak asset impact expressed on a 0–100 scale. The population-at-risk figure is an illustrative exposure proxy derived from the configured scenario population and modeled pressure/impact. It is not a count of people in danger.

## Interpretation

Use output to compare assumptions, discuss interdependencies, and identify questions for a facilitated exercise. Do not use the score as a probability, safety threshold, regulatory result, or automatic trigger for real response actions. Actual incidents require qualified incident command, verified field information, and applicable emergency plans.
