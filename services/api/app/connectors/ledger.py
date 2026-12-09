"""A record of when each supplier was last asked, kept between runs (rule 28).

Suppliers that cap requests per hour count them across runs, so a connector that only counts its
own run would break the cap by starting again at once. Each source's request times live in one
small JSON file; a connector whose supplier is sensitive to "Too Many Requests" declares a budget
(`HttpSource.batch`) and takes its data in batches: when the budget for the window is spent it
stops, and the series left over are fetched by a later run.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path


class RequestLedger:
    def __init__(self, path: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        self._path = path
        self._clock = clock
        self._times: dict[str, list[float]] = {}
        if path is not None and path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                self._times = {k: [float(t) for t in v] for k, v in loaded.items()}
            except (ValueError, AttributeError, TypeError):
                self._times = {}  # an unreadable ledger starts empty rather than blocking a run

    def used(self, source: str, window: float) -> int:
        cutoff = self._clock() - window
        return sum(1 for t in self._times.get(source, []) if t > cutoff)

    def resume_at(self, source: str, size: int, window: float) -> float:
        """When the budget has room for another request (a Unix time)."""
        cutoff = self._clock() - window
        recent = sorted(t for t in self._times.get(source, []) if t > cutoff)
        if len(recent) < size:
            return self._clock()
        return recent[len(recent) - size] + window

    def record(self, source: str, window: float) -> None:
        now = self._clock()
        kept = [t for t in self._times.get(source, []) if t > now - window]
        kept.append(now)
        self._times[source] = kept
        if self._path is not None:
            self._path.write_text(json.dumps(self._times), encoding="utf-8")
