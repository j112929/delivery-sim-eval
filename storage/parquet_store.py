from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ParquetStore:
    """Parquet persistence with explicit JSONL fallback for lightweight local CI."""

    def __init__(self) -> None:
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            self.pa = None
            self.pq = None
        else:
            self.pa = pa
            self.pq = pq

    @property
    def supports_parquet(self) -> bool:
        return self.pa is not None

    def write_rows(self, path: Path, rows: list[dict[str, Any]]) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        if self.supports_parquet:
            table = self.pa.Table.from_pylist(rows)
            self.pq.write_table(table, path)
            return path
        fallback = path.with_suffix(path.suffix + ".jsonl")
        fallback.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
        return fallback

    def read_rows(self, path: Path) -> list[dict[str, Any]]:
        if path.exists() and self.supports_parquet:
            return self.pq.read_table(path).to_pylist()
        fallback = path.with_suffix(path.suffix + ".jsonl")
        if not fallback.exists():
            return []
        return [json.loads(line) for line in fallback.read_text(encoding="utf-8").splitlines() if line]
