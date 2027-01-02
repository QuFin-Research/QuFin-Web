from datetime import date, datetime, time
from typing import Literal

from pydantic import Field

from app.data.schedule_status import ScheduleStatus
from app.schemas.base import ORIGIN_DESCRIPTION, ApiModel, DataOrigin
from app.schemas.disclaimer import SeriesDisclaimer


class Country(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    iso3: str
    iso2: str
    name: str
    currency: str
    central_bank: str
    g7: bool
    g20: bool
    gcc: bool
    em: bool = Field(description="Emerging market (IMF World Economic Outlook grouping)")
    series_count: int = Field(description="Series stored for this country")
    pillars: dict[str, int] = Field(description="Stored series per pillar")


class Indicator(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    concept: str = Field(description="Concept key shared by every country")
    name: str
    explanation: str
    acronym: str | None
    pillar: str
    series_count: int
    countries: list[str] = Field(description="ISO3 codes of the countries that have it")
    same_scale: bool = Field(
        description="False when the countries' stored values are not on one scale (rule 23)"
    )
    scale_note: str | None = Field(description="Why the stored scales differ, when they do")
    compared_as: str | None = Field(
        description="The basis countries are compared on where the stored scales differ"
    )


class PitObservation(ApiModel):
    period: date
    value: float | None
    vintage_date: date = Field(description="The day this value was first published or recorded")


class PitSeries(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    canonical_code: str
    series_id: str = Field(description="The source's own ticker")
    title: str
    units: str
    scale: float = Field(description="Multiplier of the units text (millions = 1e6)")
    frequency: str
    pillar: str
    as_of: datetime | None = Field(description="The moment asked for; null means the latest view")
    known_through: date | None = Field(
        description="Vintages dated up to and including this day were visible; null is the latest"
    )
    observations: list[PitObservation]


PillarStatus = Literal["scored", "not_scored_yet", "no_usable_data"]


class PillarScore(ApiModel):
    pillar: str
    status: PillarStatus
    score: float | None = Field(description="-3 to +3; null unless scored")
    confidence: float = Field(description="0 to 1, reported separately from the score")
    indicators: int = Field(description="Indicators that went into the score")


class PillarScores(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    country_iso3: str
    as_of: datetime
    known_through: date
    pillars: list[PillarScore]
    overall: float | None
    overall_confidence: float
    note: str


class EconomicEvent(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    canonical_code: str
    series_id: str
    title: str = Field(description="The series' name")
    units: str
    country: str | None = Field(description="ISO3")
    currency: str | None = Field(default=None, description="The country's currency, ISO 4217")
    cycle: Literal["leading", "coincident", "lagging"] | None = Field(
        default=None, description="When the series tends to turn relative to the business cycle"
    )
    period: date
    frequency: str = Field(default="", description="What `period` is: Monthly, Quarterly, ...")
    release_date: date = Field(
        description="The publisher's day, or an estimate where `estimated` is true"
    )
    estimated: bool = Field(
        default=False, description="No publisher gave the day: it comes from the usual lag"
    )
    schedule_status: ScheduleStatus = Field(
        default="confirmed",
        description="Show no day for `not_scheduled` and `unavailable`; `schedule_note` says why",
    )
    schedule_note: str | None = None
    local_date: date = Field(
        description="The day on the user's calendar (`tz`); the publisher's if no hour is known"
    )
    release_time_utc: time | None = Field(description="Empty until the release time is recorded")
    release_at: datetime | None = Field(
        default=None, description="The moment of release in UTC; empty until the hour is recorded"
    )
    release_at_local: datetime | None = Field(
        default=None,
        description="The same moment on the clock of the requested zone (`tz`), with its offset",
    )
    time_zone: str = Field(default="UTC", description="The zone `release_at_local` is shown in")
    publisher_time_zone: str | None = Field(
        default=None, description="The publisher's own zone, e.g. America/New_York"
    )
    time_source: str | None = Field(
        default=None, description="The publisher calendar the hour comes from"
    )
    status: Literal["released", "scheduled"]
    previous_value: float | None
    consensus_estimate: float | None = Field(
        description="Empty until a licensed consensus feed supplies it"
    )
    consensus_source: str | None
    actual_value: float | None = Field(description="The first print, as published at the release")
    surprise_score: float | None = Field(
        description="Standardised actual minus consensus; empty without consensus and history"
    )
    first_observed_at: datetime | None = Field(
        default=None, description="When QuFin first saw the figure; empty for older history"
    )
    delay_seconds: int | None = Field(
        default=None,
        description="Seconds from the publisher's confirmed time to `first_observed_at`",
    )


class LiveFigure(ApiModel):
    """One figure as it arrives, sent on the live feed."""

    id: int
    series_id: str
    period: date
    value: float | None
    first_observed_at: datetime
    delay_seconds: int | None


class CalendarRelease(ApiModel):
    """One release as a calendar row: a bloc release when the publisher issues several countries
    at once, otherwise the indicators of one report that came out together."""

    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    kind: Literal["bloc", "release"] = Field(
        description="`bloc`: several countries published together; `release`: one country's report"
    )
    publisher: str | None
    release_name: str | None
    release_date: date = Field(
        description="The publisher's day, or an estimate where `estimated` is true"
    )
    estimated: bool = Field(
        default=False, description="No publisher gave the day: it comes from the usual lag"
    )
    schedule_status: ScheduleStatus = Field(
        default="confirmed",
        description="Show no day for `not_scheduled` and `unavailable`; `schedule_note` says why",
    )
    schedule_note: str | None = None
    local_date: date = Field(description="The day on the user's calendar (`tz`)")
    release_at: datetime | None = Field(
        default=None, description="The moment of release in UTC; empty until the hour is recorded"
    )
    release_at_local: datetime | None = Field(
        default=None, description="The same moment on the clock of the requested zone (`tz`)"
    )
    time_zone: str = Field(default="UTC", description="The zone `release_at_local` is shown in")
    publisher_time_zone: str | None = None
    time_source: str | None = None
    status: Literal["released", "scheduled"] = Field(
        description="`released` once every indicator in it has come out"
    )
    countries: list[str] = Field(description="ISO3 codes, sorted")
    indicators: int = Field(description="How many events the release holds")
    events: list[EconomicEvent]


class ComparisonPoint(ApiModel):
    period: date
    value: float


class ComparisonRow(ApiModel):
    iso3: str
    country: str
    series_id: str = Field(description="The source's own ticker")
    canonical_code: str | None
    publisher: str | None
    source_name: str | None
    variant: str | None = Field(
        default=None, description="The definition behind the shared name, e.g. HICP (rule 18)"
    )
    period: date = Field(description="The latest period, on the comparison basis")
    value: float = Field(description="The latest value on the comparison basis")
    change_3m: float | None = Field(description="Points against three months earlier")
    change_12m: float | None = Field(description="Points against twelve months earlier")
    converted: bool = Field(
        description="True when the stored series is not on the comparison basis and was converted"
        " (the US price index becomes its year-on-year change)"
    )
    stored_as: str = Field(description="The units the series is stored in, as the source states")
    usable: bool = Field(description="False when the series is overdue; it is shown, not ranked")
    status_note: str = Field(description="Release status in words")
    disclaimers: list[SeriesDisclaimer] = Field(
        default_factory=list,
        description="What to know before using the series (rule 46); show it with the series",
    )
    history: list[ComparisonPoint] = Field(description="The last 36 months on the same basis")


class MissingCountry(ApiModel):
    iso3: str
    name: str


class Comparison(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    concept: str
    name: str
    explanation: str
    basis: str = Field(description="What the compared number is, e.g. Year-on-year change")
    unit: str
    method: str = Field(description="How each country's stored series was brought to the basis")
    higher_is: str
    notices: list[str] = Field(default_factory=list, description="Anything the reader must know")
    rows: list[ComparisonRow] = Field(description="Ranked, highest value first; unusable last")
    missing: list[MissingCountry] = Field(
        description="Countries in the taxonomy with no series yet"
    )
