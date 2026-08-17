from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from typing import Callable, Iterable, TypeVar


T = TypeVar("T")
R = TypeVar("R")


def execute_jobs(jobs: Iterable[T], worker: Callable[[T], R], workers: int) -> list[R]:
    """Use process isolation for CARLA workers while retaining deterministic result order."""
    job_list = list(jobs)
    if workers <= 1:
        return [worker(job) for job in job_list]
    try:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            return list(executor.map(worker, job_list))
    except PermissionError:
        # Some restricted CI sandboxes prohibit POSIX semaphores. The job and
        # artifact contracts remain worker-independent, so serial execution is
        # a safe local fallback rather than a change to experiment semantics.
        return [worker(job) for job in job_list]
