from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any

import yaml

from attribution.regression_attribution import attribute_regression
from simulator.types import MetricDistribution
from delivery_sim_eval.statistics.bootstrap import paired_bootstrap
from delivery_sim_eval.statistics.kll import KLLSketch
from delivery_sim_eval.statistics.paired_diff import pair_metric_rows
from delivery_sim_eval.statistics.regression import classify_regression
from storage.parquet_store import ParquetStore


def _merged_sketch(values: list[float], k: int) -> KLLSketch:
    """Mirror distributed aggregation: create local sketches then centrally merge."""
    global_sketch = KLLSketch(k=k)
    for start in range(0, len(values), 50):
        worker_sketch = KLLSketch(k=k, seed=42 + start)
        worker_sketch.extend(values[start:start + 50])
        global_sketch.merge(worker_sketch)
    return global_sketch


def _distribution(metric_name: str, values: list[float], k: int) -> tuple[MetricDistribution, KLLSketch]:
    sketch = _merged_sketch(values, k)
    return MetricDistribution(
        metric_name=metric_name, count=sketch.count,
        min_value=sketch.min_value if sketch.count else 0.0,
        max_value=sketch.max_value if sketch.count else 0.0,
        mean=sketch.mean, quantiles=sketch.quantiles(), sketch=sketch.to_base64(),
    ), sketch


def analyze_experiment(project_root: Path, output_dir: Path, experiment_id: str) -> dict[str, Any]:
    experiment_dir = output_dir / experiment_id
    experiment = json.loads((experiment_dir / "experiment.json").read_text(encoding="utf-8"))
    metrics_config = yaml.safe_load((project_root / "configs" / "metrics.yaml").read_text(encoding="utf-8"))["metrics"]
    defaults = yaml.safe_load((project_root / "configs" / "default.yaml").read_text(encoding="utf-8"))
    rows = ParquetStore().read_rows(experiment_dir / "metrics.parquet")
    baseline_version, candidate_version = experiment["baseline_version"], experiment["candidate_version"]
    metric_names = sorted({str(row["metric_name"]) for row in rows})
    started = perf_counter()
    result_metrics: dict[str, Any] = {}
    sketches_dir = experiment_dir / "sketches"
    for metric_name in metric_names:
        pairs = pair_metric_rows(rows, metric_name, baseline_version, candidate_version)
        if not pairs:
            continue
        baseline_values = [pair.baseline for pair in pairs]
        candidate_values = [pair.candidate for pair in pairs]
        baseline, baseline_sketch = _distribution(metric_name, baseline_values, int(defaults["kll"]["k"]))
        candidate, candidate_sketch = _distribution(metric_name, candidate_values, int(defaults["kll"]["k"]))
        sketches_dir.mkdir(exist_ok=True)
        (sketches_dir / f"{metric_name}_baseline.kll").write_bytes(baseline_sketch.to_bytes())
        (sketches_dir / f"{metric_name}_candidate.kll").write_bytes(candidate_sketch.to_bytes())
        quantile_diffs = {key: candidate.quantiles[key] - baseline.quantiles[key] for key in baseline.quantiles}
        settings = metrics_config.get(metric_name, {"threshold": 0.1, "worse_is_higher": True})
        worse_is_higher = bool(settings["worse_is_higher"])
        bootstrap = paired_bootstrap(
            baseline_values, candidate_values,
            iterations=int(defaults["bootstrap"]["iterations"]),
            confidence_level=float(defaults["bootstrap"]["confidence_level"]),
            seed=int(defaults["bootstrap"]["seed"]), worse_is_higher=worse_is_higher,
        )
        classification = classify_regression(
            quantile_diffs, bootstrap, threshold=float(settings["threshold"]), worse_is_higher=worse_is_higher,
        )
        result_metrics[metric_name] = {
            "domain": next(row["domain"] for row in rows if row["metric_name"] == metric_name),
            "baseline": asdict(baseline), "candidate": asdict(candidate),
            "absolute_mean_diff": candidate.mean - baseline.mean,
            "relative_mean_diff": (candidate.mean - baseline.mean) / baseline.mean if baseline.mean else 0.0,
            "kll_quantile_diffs": quantile_diffs,
            "bootstrap": bootstrap.to_dict(),
            "classification": str(classification),
            "threshold": float(settings["threshold"]),
            "worse_is_higher": worse_is_higher,
            "attribution": attribute_regression(pairs, worse_is_higher=worse_is_higher),
        }
    ranking = [
        {"metric_name": name, "classification": metric["classification"],
         "impact": max(0.0, metric["bootstrap"]["mean_diff"] * (1 if metric["worse_is_higher"] else -1)),
         "top_scenario": metric["attribution"]["scenarios"][0] if metric["attribution"]["scenarios"] else None}
        for name, metric in result_metrics.items()
        if metric["classification"] not in {"NOISY", "CLEAR_IMPROVEMENT"}
    ]
    ranking.sort(key=lambda item: item["impact"], reverse=True)
    summary = {
        "experiment_id": experiment_id,
        "baseline": baseline_version,
        "candidate": candidate_version,
        "runs": len({row["run_id"] for row in rows}),
        "metrics": result_metrics,
        "top_regressions": ranking[:20],
        "performance": {
            "metrics_processing_seconds": perf_counter() - started,
            "kll_merge_model": "worker-local KLL sketches merged centrally",
            "bootstrap_analysis_iterations": int(defaults["bootstrap"]["iterations"]),
        },
    }
    (experiment_dir / "experiment_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
