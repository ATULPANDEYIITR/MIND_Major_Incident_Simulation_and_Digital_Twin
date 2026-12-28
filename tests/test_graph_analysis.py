import unittest

from mind.graph_analysis import analyze_dependency_graph
from mind.models import Asset, Scenario


def build_branching_scenario():
    return Scenario(
        scenario_id="branching_graph",
        name="Branching graph",
        incident_type="Infrastructure",
        description="A fictional graph used to test dependency analysis.",
        base_intensity=0.5,
        exposed_population=100,
        assets=(
            Asset("source", "Source", "Utilities", 0.9, 0.8, 0.7),
            Asset("left", "Left branch", "Services", 0.8, 0.7, 0.6, ("source",)),
            Asset("right", "Right branch", "Services", 0.7, 0.6, 0.5, ("source",)),
            Asset("terminal", "Terminal service", "Services", 0.9, 0.9, 0.8, ("left", "right")),
        ),
    )


class DependencyGraphAnalysisTests(unittest.TestCase):
    def test_summary_reports_sources_leaves_edges_and_depth(self):
        analysis = analyze_dependency_graph(build_branching_scenario())
        self.assertEqual(
            analysis["summary"],
            {
                "node_count": 4,
                "dependency_edge_count": 4,
                "maximum_dependency_depth": 2,
                "source_asset_ids": ["source"],
                "terminal_asset_ids": ["terminal"],
                "bottleneck_candidate_ids": ["source"],
            },
        )

    def test_downstream_counts_are_transitive_and_unique(self):
        analysis = analyze_dependency_graph(build_branching_scenario())
        by_id = {item["asset_id"]: item for item in analysis["assets"]}
        self.assertEqual(by_id["source"]["direct_dependant_count"], 2)
        self.assertEqual(by_id["source"]["downstream_dependant_count"], 3)
        self.assertEqual(by_id["left"]["downstream_dependant_count"], 1)
        self.assertEqual(by_id["terminal"]["downstream_dependant_count"], 0)

    def test_attention_index_matches_documented_formula(self):
        analysis = analyze_dependency_graph(build_branching_scenario())
        source = next(item for item in analysis["assets"] if item["asset_id"] == "source")
        expected = 0.9 * 0.8 * 0.7 * (1 + 3 / 3) * 100
        self.assertAlmostEqual(source["structural_attention_index"], expected, places=2)

    def test_results_are_deterministic_and_sorted(self):
        scenario = build_branching_scenario()
        first = analyze_dependency_graph(scenario)
        second = analyze_dependency_graph(scenario)
        self.assertEqual(first, second)
        scores = [item["structural_attention_index"] for item in first["assets"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_single_node_graph_is_supported(self):
        scenario = Scenario(
            scenario_id="single_node",
            name="Single node",
            incident_type="Test",
            description="One node with no dependencies.",
            base_intensity=0.4,
            exposed_population=0,
            assets=(Asset("only", "Only node", "Test", 0.5, 0.5, 0.5),),
        )
        analysis = analyze_dependency_graph(scenario)
        self.assertEqual(analysis["summary"]["maximum_dependency_depth"], 0)
        self.assertEqual(analysis["summary"]["source_asset_ids"], ["only"])
        self.assertEqual(analysis["summary"]["terminal_asset_ids"], ["only"])


if __name__ == "__main__":
    unittest.main()
