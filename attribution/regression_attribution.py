from __future__ import annotations

from attribution.ranking import AttributionItem, rank_clusters
from attribution.scenario_cluster import cluster_by_category, cluster_by_scenario
from delivery_sim_eval.statistics.paired_diff import PairedValue


def attribute_regression(pairs: list[PairedValue], *, worse_is_higher: bool) -> dict[str, list[dict]]:
    """Produce category then scenario rankings for the dashboard drill-down."""
    return {
        "categories": [item.to_dict() for item in rank_clusters(cluster_by_category(pairs), level="category", worse_is_higher=worse_is_higher)],
        "scenarios": [item.to_dict() for item in rank_clusters(cluster_by_scenario(pairs), level="scenario", worse_is_higher=worse_is_higher)],
    }
