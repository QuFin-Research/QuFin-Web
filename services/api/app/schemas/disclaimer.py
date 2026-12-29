from typing import Literal

from pydantic import Field

from app.domain.disclaimers import disclaimers_for
from app.schemas.base import ApiModel


class SeriesDisclaimer(ApiModel):
    """One known issue of a series, shown to the reader before any use of it (rule 46)."""

    kind: Literal["missing", "calculated", "merged", "break", "match", "history"] = Field(
        description="missing periods; calculated by QuFin; merged from two sources; a break in "
        "the series; not an exact match of the shared indicator; a late start"
    )
    text: str


def series_disclaimers(series_id: str) -> list[SeriesDisclaimer]:
    return [SeriesDisclaimer(kind=d.kind, text=d.text) for d in disclaimers_for(series_id)]
