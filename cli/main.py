from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from runner.analyzer import analyze_experiment
from runner.experiment_runner import ExperimentRunner


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _output_path(project_root: Path, output: str | None) -> Path:
    return (project_root / output).resolve() if output and not Path(output).is_absolute() else Path(output).resolve() if output else project_root / "outputs"


def _print_summary(summary: dict) -> None:
    metrics = summary["metrics"]
    print(f"{summary['runs']} simulations completed")
    for label, name, percentage in (("Success", "task_success", True), ("Collision", "collision_rate", True), ("Route completion", "route_completion", True)):
        if name in metrics:
            base, candidate = metrics[name]["baseline"]["mean"], metrics[name]["candidate"]["mean"]
            if percentage:
                print(f"{label}: {base:.1%} → {candidate:.1%}")
            else:
                print(f"{label}: {base:.3f} → {candidate:.3f}")
    if "planner_latency" in metrics:
        planner = metrics["planner_latency"]
        print("\nPlanner latency P95")
        print(f"KLL: {planner['kll_quantile_diffs']['p95']:+.2f} ms")
        bootstrap = planner["bootstrap"]
        print(f"Bootstrap: {bootstrap['mean_diff']:+.2f} ms  {bootstrap['confidence_level']:.0%} CI [{bootstrap['ci_low']:+.2f}, {bootstrap['ci_high']:+.2f}]")
        print(f"Classification: {planner['classification']}")
        top = planner["attribution"]["scenarios"][:3]
        if top:
            print("Top contributing scenarios:")
            for index, item in enumerate(top, start=1):
                print(f"{index}. {item['key']}  {item['metric_diff']:+.2f} ms")


def command_run(args: argparse.Namespace) -> int:
    root = _project_root()
    runner = ExperimentRunner(root, _output_path(root, args.output))
    experiment, _, run_summary = runner.run(
        baseline=args.baseline, candidate=args.candidate, scenario_set=args.scenario_set,
        seeds=args.seeds, workers=args.workers, simulator=args.simulator, sweep=args.sweep,
    )
    analysis = analyze_experiment(root, runner.output_dir, experiment.experiment_id)
    _print_summary(analysis)
    if run_summary["failed_runs"]:
        print(f"\nWarning: {len(run_summary['failed_runs'])} runs failed. See run_summary.json.", file=sys.stderr)
        return 1
    return 0


def command_analyze(args: argparse.Namespace) -> int:
    root = _project_root()
    summary = analyze_experiment(root, _output_path(root, args.output), args.experiment)
    _print_summary(summary)
    return 0


def command_dashboard(args: argparse.Namespace) -> int:
    root = _project_root()
    output = _output_path(root, args.output)
    try:
        import streamlit  # noqa: F401
    except ImportError:
        print("The dashboard needs Streamlit. Install project dependencies first: pip install -e .", file=sys.stderr)
        return 2
    app = root / "dashboard" / "app.py"
    return subprocess.run([sys.executable, "-m", "streamlit", "run", str(app), "--", "--output", str(output)], cwd=root).returncode


def command_replay(args: argparse.Namespace) -> int:
    root = _project_root()
    output = _output_path(root, args.output)
    matches = list(output.glob(f"*/runs/{args.run_id}"))
    if not matches:
        print(f"Run {args.run_id} was not found under {output}", file=sys.stderr)
        return 2
    run_dir = matches[0]
    print(run_dir)
    metadata = run_dir / "run_metadata.json"
    if metadata.exists():
        print(metadata.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="delivery-sim", description="Autonomous delivery simulation evaluation platform")
    subcommands = parser.add_subparsers(dest="command", required=True)
    run = subcommands.add_parser("run", help="run paired baseline/candidate simulations and analyze them")
    run.add_argument("--baseline", required=True)
    run.add_argument("--candidate", required=True)
    run.add_argument("--scenario-set", default="core20")
    run.add_argument("--seeds", type=int, default=10)
    run.add_argument("--workers", type=int, default=1)
    run.add_argument("--simulator", choices=("synthetic", "carla"), default="synthetic")
    run.add_argument("--sweep", action="store_true", help="expand declared scenario parameter grids")
    run.add_argument("--output")
    run.set_defaults(handler=command_run)
    analyze = subcommands.add_parser("analyze", help="recompute KLL, bootstrap, classification, and attribution")
    analyze.add_argument("--experiment", required=True)
    analyze.add_argument("--output")
    analyze.set_defaults(handler=command_analyze)
    dashboard = subcommands.add_parser("dashboard", help="open the Streamlit MVP dashboard")
    dashboard.add_argument("--output")
    dashboard.set_defaults(handler=command_dashboard)
    replay = subcommands.add_parser("replay", help="locate replay/debug artifacts for a run")
    replay.add_argument("--run-id", required=True)
    replay.add_argument("--output")
    replay.set_defaults(handler=command_replay)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
