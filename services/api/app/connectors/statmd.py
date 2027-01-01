"""Moldova's National Bureau of Statistics: its PxWeb service (statbank.statistica.md).

The service states its own limit (`?config`, read 1 Jan 2027): 10 calls in 10 seconds.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

_FOLDER = "/PxWeb/api/v1/en/40%20Statistica%20economica/05%20PRE/PRE010/serii%20lunare"
# table: (its first variable, what its value column must say)
_TABLES = {
    "PRE012600": ("Grupe de marfuri si servicii", "corresponding month of the previous year=100"),
    "PRE012300": ("Grupe majore", "December 1993=100"),
}


class StatmdError(SourceError):
    pass


def parse_table(body: dict[str, Any], expected: str) -> list[tuple[date, float]]:
    """The months of the total row, oldest first; months not yet published are left out."""
    try:
        column = body["columns"][-1]["text"]
        rows = [(r["key"], r["values"][0]) for r in body["data"]]
    except (KeyError, IndexError, TypeError) as exc:
        raise StatmdError("The table is not in the shape expected") from exc
    if expected not in column:
        raise StatmdError(f"The table now holds {column!r}, not {expected!r}")
    found: list[tuple[date, float]] = []
    for key, text in rows:
        if len(key) != 3 or key[0] != "0":
            raise StatmdError(f"Unexpected row {key}")
        try:
            value = float(text)
        except ValueError:  # "." and ".." mark months with no figure
            continue
        found.append((date(int(key[1]), int(key[2]), 1), value))
    if not found:
        raise StatmdError("The table holds no figures")
    return sorted(found)


class StatmdClient(HttpSource):
    source = "statmd"
    min_interval = 1.1  # rule 28: at most 10 calls in 10 seconds
    error = StatmdError

    def __init__(self, base_url: str = "https://statbank.statistica.md", **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        kwargs.setdefault("headers", {"Content-Type": "application/json"})
        super().__init__(base_url, **kwargs)

    def _table(self, table: str) -> list[tuple[date, float]]:
        variable, expected = _TABLES[table]
        query = {
            "query": [{"code": variable, "selection": {"filter": "item", "values": ["0"]}}],
            "response": {"format": "json"},
        }
        return parse_table(self.post_json(f"{_FOLDER}/{table}.px", query, table), expected)

    def published_rate(self) -> list[tuple[date, float]]:
        """The Bureau's own 12-month rate, from January 2000."""
        return [(p, round(v - 100, 4)) for p, v in self._table("PRE012600")]

    def computed_rate(self) -> list[tuple[date, float]]:
        """The 12-month rate worked out from the Bureau's index, from January 1995."""
        index = dict(self._table("PRE012300"))
        return [
            (p, round((v / index[p.replace(year=p.year - 1)] - 1) * 100, 4))
            for p, v in sorted(index.items())
            if p.replace(year=p.year - 1) in index
        ]
