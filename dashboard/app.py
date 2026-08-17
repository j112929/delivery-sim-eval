from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--output", default=str(ROOT / "outputs"))
    return parser.parse_known_args()[0]


def _experiments(output: Path) -> list[Path]:
    return sorted(output.glob("exp_*/experiment_summary.json"), reverse=True)


def main() -> None:
    import streamlit as st

    output = Path(_arguments().output)
    st.set_page_config(page_title="Delivery Sim Eval", page_icon="🚚", layout="wide")
    st.title("Delivery Simulation Evaluation")
    summaries = _experiments(output)
    if not summaries:
        st.info("No analyzed experiment found. Run `delivery-sim run` first.")
        return
    selected_path = st.sidebar.selectbox("Experiment", summaries, format_func=lambda path: path.parent.name)
    summary = json.loads(selected_path.read_text(encoding="utf-8"))
    page = st.sidebar.radio("Page", ["Experiment Summary", "Metric Comparison", "Top Regressions", "Scenario Drilldown"])
    metrics = summary["metrics"]
    if page == "Experiment Summary":
        st.caption(f"{summary['baseline']} → {summary['candidate']} · {summary['runs']} paired simulations")
        selected_names = ["task_success", "collision_rate", "route_completion", "planner_latency"]
        columns = st.columns(5)
        for column, name in zip(columns[:4], selected_names):
            if name in metrics:
                metric = metrics[name]
                before, after = metric["baseline"]["mean"], metric["candidate"]["mean"]
                unit = "ms" if "latency" in name else ""
                column.metric(name.replace("_", " ").title(), f"{after:.3f}{unit}", f"{after - before:+.3f}{unit}")
        columns[4].metric("Regressions", sum(metric["classification"] not in {"NOISY", "CLEAR_IMPROVEMENT"} for metric in metrics.values()))
        st.subheader("Experiment performance")
        st.json(summary["performance"])
    elif page == "Metric Comparison":
        name = st.selectbox("Metric", sorted(metrics))
        metric = metrics[name]
        st.subheader(name.replace("_", " ").title())
        table = []
        for quantile in ("p50", "p90", "p95", "p99"):
            table.append({"Quantile": quantile.upper(), "Baseline": metric["baseline"]["quantiles"][quantile],
                          "Candidate": metric["candidate"]["quantiles"][quantile], "KLL diff": metric["kll_quantile_diffs"][quantile]})
        st.dataframe(table, use_container_width=True, hide_index=True)
        bootstrap = metric["bootstrap"]
        first, second, third = st.columns(3)
        first.metric("Paired scenario effect", f"{bootstrap['mean_diff']:+.3f}")
        second.metric("Bootstrap CI", f"[{bootstrap['ci_low']:+.3f}, {bootstrap['ci_high']:+.3f}]")
        third.metric("Classification", metric["classification"])
        st.caption("KLL quantile movement and paired bootstrap effect estimate different quantities; disagreement is retained deliberately.")
    elif page == "Top Regressions":
        rows = []
        for regression in summary["top_regressions"]:
            row = {"Metric": regression["metric_name"], "Classification": regression["classification"], "Impact": regression["impact"]}
            if regression["top_scenario"]:
                row["Top scenario"] = regression["top_scenario"]["key"]
            rows.append(row)
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        name = st.selectbox("Metric", sorted(metrics), key="drill_metric")
        attribution = metrics[name]["attribution"]
        level = st.radio("Breakdown", ["categories", "scenarios"], horizontal=True)
        rows = attribution[level]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        st.caption("Use `delivery-sim replay --run-id …` to open the trajectory, events, metrics, scenario, and run metadata bundle for a selected run.")


if __name__ == "__main__":
    main()
