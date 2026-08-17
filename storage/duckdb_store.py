from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class DuckDBStore:
    """DuckDB index for local MVP; SQLite fallback keeps the basic CLI runnable."""

    def __init__(self, path: Path):
        self.path = path
        try:
            import duckdb
        except ImportError:
            self.connection = sqlite3.connect(path.with_suffix(".sqlite"))
            self.engine = "sqlite-fallback"
        else:
            self.connection = duckdb.connect(str(path))
            self.engine = "duckdb"
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS experiments (experiment_id VARCHAR PRIMARY KEY, metadata VARCHAR)"
        )

    def save_experiment(self, experiment_id: str, metadata: dict[str, Any]) -> None:
        serialized = json.dumps(metadata, sort_keys=True)
        self.connection.execute("DELETE FROM experiments WHERE experiment_id = ?", [experiment_id])
        self.connection.execute("INSERT INTO experiments VALUES (?, ?)", [experiment_id, serialized])
        self.connection.commit()

    def list_experiments(self) -> list[str]:
        return [row[0] for row in self.connection.execute("SELECT experiment_id FROM experiments ORDER BY experiment_id DESC").fetchall()]

    def close(self) -> None:
        self.connection.close()
