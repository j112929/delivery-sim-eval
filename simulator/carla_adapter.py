from __future__ import annotations

import math
import random
from time import perf_counter

from simulator.base import SimulatorAdapter
from simulator.types import Scenario, SimulationFrame, SimulationResult


class CarlaAdapter(SimulatorAdapter):
    """CARLA boundary adapter; downstream systems only see normalized telemetry."""

    name = "carla"

    def __init__(self, host: str = "127.0.0.1", port: int = 2000, timeout_seconds: float = 20.0):
        try:
            import carla  # type: ignore
        except ImportError as exc:  # pragma: no cover - needs a local CARLA install
            raise RuntimeError(
                "CARLA is not installed. Install the 'carla' extra and run a CARLA server, "
                "or use --simulator synthetic for the deterministic MVP adapter."
            ) from exc
        self.carla = carla
        self.client = carla.Client(host, port)
        self.client.set_timeout(timeout_seconds)

    def run(self, scenario: Scenario, seed: int, version: str) -> SimulationResult:  # pragma: no cover
        world = self.client.get_world()
        if world.get_map().name.split("/")[-1] != scenario.map_name:
            world = self.client.load_world(scenario.map_name)
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 0.05
        world.apply_settings(settings)
        raise NotImplementedError(
            "Connect your CARLA ScenarioRunner route/actor setup in CarlaAdapter.run. "
            "The normalized output contract and all downstream infrastructure are ready."
        )


class SyntheticDeliveryAdapter(SimulatorAdapter):
    """Fast deterministic development adapter that imitates low-speed delivery runs."""

    name = "synthetic"

    def __init__(self, max_steps: int = 180, dt_seconds: float = 0.1):
        self.max_steps = max_steps
        self.dt_seconds = dt_seconds

    def run(self, scenario: Scenario, seed: int, version: str) -> SimulationResult:
        # World randomness is keyed only by scenario + seed. Baseline and
        # candidate therefore encounter the same synthetic actor trajectory.
        rng = random.Random(f"{scenario.id}:{seed}")
        is_candidate = version.lower() not in {"baseline", "planner_v1", "v1"}
        risky = {"blocked_lane", "deadlock", "intersection", "occlusion", "construction_zone"}
        risk = 0.0
        if scenario.category in risky:
            risk += 0.38
        if "occluded" in scenario.id or "between_cars" in scenario.id:
            risk += 0.18
        candidate_penalty = (3.0 + 8.0 * risk) if is_candidate and risk else 0.0
        target_speed = float(scenario.ego.get("target_speed_mps", 3.0))
        start, goal = scenario.ego["start"], scenario.ego["goal"]
        route_length = math.dist((float(start["x"]), float(start["y"])), (float(goal["x"]), float(goal["y"])))
        x, y = float(start["x"]), float(start["y"])
        direction = 1.0 if goal["x"] >= x else -1.0
        speed = 0.0
        events: list[dict[str, object]] = []
        frames: list[SimulationFrame] = []
        blocked_from = rng.randint(30, 80) if risk else -1
        blocked_duration = 0.0
        collision = False
        started = perf_counter()
        for step in range(self.max_steps):
            timestamp = step * self.dt_seconds
            actor_distance = max(0.25, 8.0 + rng.gauss(0, 1.4) - risk * 3.8)
            ttc = max(0.15, actor_distance / max(speed, 0.3))
            should_block = risk > 0.0 and blocked_from <= step < blocked_from + int(14 + risk * 35)
            desired_speed = target_speed * (0.12 if should_block else 1.0)
            acceleration = max(-3.8, min(2.2, (desired_speed - speed) / self.dt_seconds * 0.18 + rng.gauss(0, 0.25)))
            speed = max(0.0, speed + acceleration * self.dt_seconds)
            x += direction * speed * self.dt_seconds
            if should_block:
                blocked_duration += self.dt_seconds
            if should_block and step == blocked_from:
                events.append({"type": "blocked", "timestamp": timestamp, "reason": scenario.category})
            if acceleration < -2.6:
                events.append({"type": "hard_brake", "timestamp": timestamp})
            collision_risk = 0.002 + risk * 0.012 + (0.008 if is_candidate and risk > 0.3 else 0.0)
            if not collision and rng.random() < collision_risk / self.max_steps:
                collision = True
                events.append({"type": "collision", "timestamp": timestamp, "other_actor": "dynamic_actor"})
            planner_latency = max(2.0, 11.5 + rng.gauss(0, 2.0) + candidate_penalty + (10.0 if should_block and is_candidate else 0.0))
            perception_latency = max(2.0, 16.0 + rng.gauss(0, 2.4) + risk * 1.4)
            control_latency = max(0.5, 3.0 + rng.gauss(0, 0.45))
            frames.append(SimulationFrame(
                timestamp=timestamp, x=x, y=y, speed_mps=speed, acceleration_mps2=acceleration,
                yaw=float(start.get("yaw", 0.0)), nearest_actor_distance_m=actor_distance, ttc_seconds=ttc,
                planner_latency_ms=planner_latency, perception_latency_ms=perception_latency,
                control_latency_ms=control_latency,
                cpu_utilization=min(1.0, max(0.05, 0.43 + rng.gauss(0, 0.07) + candidate_penalty / 100)),
                gpu_utilization=min(1.0, max(0.03, 0.30 + rng.gauss(0, 0.06))),
                memory_usage_mb=max(400.0, 1300.0 + rng.gauss(0, 55.0) + candidate_penalty * 6),
                dropped_frame=rng.random() < (0.002 + risk * 0.004),
            ))
            if abs(x - float(goal["x"])) < 1.0:
                break
        route_completion = min(1.0, abs(x - float(start["x"])) / max(route_length, 1.0))
        if blocked_duration > 3.0:
            events.append({"type": "deadlock", "timestamp": frames[-1].timestamp, "blocked_duration": blocked_duration})
        if route_completion >= 0.98 and not collision:
            events.append({"type": "goal_reached", "timestamp": frames[-1].timestamp})
        return SimulationResult(
            frames=frames, events=events,
            metadata={"adapter": self.name, "wall_clock_seconds": perf_counter() - started,
                      "route_completion": route_completion, "scenario_id": scenario.id,
                      "seed": seed, "version": version},
        )
