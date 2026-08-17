# Delivery Sim Eval

An open-source, simulator-independent evaluation and regression platform for low-speed autonomous delivery vehicles. It is designed around repeatable paired scenarios, not model training:

```text
Scenario library → simulation workers → offline metrics → KLL distribution shift
                                            ↘ paired bootstrap effect ↘ classification
                                                                        ↘ attribution → replay
```

The MVP includes a deterministic synthetic delivery adapter so the complete evaluation loop runs locally and in CI. `CarlaAdapter` is an explicit boundary for CARLA + ScenarioRunner integration; metrics, storage, statistics, and dashboards never import CARLA objects.

## Quick start

```bash
cd delivery-sim-eval
python3 -m pip install -e .
delivery-sim run --baseline baseline --candidate candidate --scenario-set core20 --seeds 10
delivery-sim dashboard
```

The standard run has 20 scenarios × 10 seeds × baseline/candidate = 400 simulations. Use `--sweep` to expand declared YAML parameter grids. The supplied crossing scenario expands to 4 pedestrian speeds × 3 trigger distances; with five seeds, that scenario produces 60 paired-version cases.

For an installed CARLA server, use `--simulator carla`. The adapter intentionally does not fall back to synthetic mode: CARLA runs should be genuinely CARLA-backed. Complete the ScenarioRunner actor/route bridge in `simulator/carla_adapter.py` for a deployed CARLA environment.

## Commands

```bash
delivery-sim run --baseline planner_v1 --candidate planner_v2 --scenario-set core20 --seeds 10
delivery-sim analyze --experiment exp_20260815_120000_abcdef
delivery-sim dashboard
delivery-sim replay --run-id abc123
```

`run` also calls `analyze`, producing an `experiment_summary.json` with distributions, paired effects, regression classifications, and ranked contributors.

## What is stored

Each experiment records its manifest, config/code identity, long-form metrics, merged KLL sketches, and summary. Every run has an independent replay bundle:

```text
outputs/<experiment>/runs/<run-id>/
  trajectory.parquet             # .jsonl fallback when PyArrow is unavailable
  metrics.json
  events.json
  scenario.yaml
  run_metadata.json
  kll_sketch.bin
```

The strict pairing key is `scenario_id + seed`. The analyzer drops unpaired records instead of inventing a pairing.

## Statistical interpretation

KLL and bootstrap intentionally answer different questions:

| Signal | Quantity |
| --- | --- |
| KLL | `Q95(candidate) - Q95(baseline)` — distribution / tail shift |
| Paired bootstrap | mean distribution of `candidate_i - baseline_i` — paired scenario effect |

The dashboard displays both values and does not hide disagreement. The classifier emits `CLEAR_REGRESSION`, `CLEAR_IMPROVEMENT`, `TAIL_SHIFT`, `BROAD_SHIFT`, `MIXED`, or `NOISY` based on configurable thresholds in `configs/metrics.yaml`.

## Development

```bash
make test
make demo
docker compose --profile demo up
```

`pyarrow`, DuckDB, and Streamlit are declared project dependencies. To retain a fast local/unit-test loop when these optional runtime packages are not installed, the storage layer writes a clearly named `.parquet.jsonl` fallback and uses a local SQLite index; production/local benchmark runs should install the declared dependencies and use native Parquet + DuckDB.

## Architecture boundaries

- **Simulator:** `simulator/base.py` defines the only simulator interface.
- **Scenarios:** YAML schema, parser, parameter sweeps, and a core library of 20 delivery-focused cases.
- **Metrics:** safety, progress, behavior, comfort, and system calculators operate only on normalized frames/events.
- **Workers:** each writes independent metric and replay artifacts; KLL sketches are mergeable centrally.
- **Analysis:** KLL quantiles and paired bootstrap are separate, explicit signals.
- **Attribution:** category then scenario ranking uses harmful paired metric effect × frequency × confidence.
- **Storage:** long-form Parquet with DuckDB index now; replaceable by S3/MinIO + ClickHouse later.

This project deliberately excludes perception training, custom vehicle physics, HD map creation, and production Kubernetes deployment.
