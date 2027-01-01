"""What a publisher has said about a release, said the same on the calendar and the timetable."""

from datetime import UTC, date, datetime

from app.connectors.throttle import Throttle, supplier
from app.jobs import build_calendar


def publisher_news(session, today: date, rows: list) -> dict[str, str]:
    """By series: a supplier's notice in force over its release, or a day its calendar moved."""
    notices = Throttle().paused()
    moved, _ = build_calendar.date_changes(session, today)
    news: dict[str, str] = {}
    for event, series in rows:
        if old := moved.get((series.source, series.release_name, event.release_date)):
            news[series.id] = f"Moved from {old:%d %b} by the publisher's calendar"
        noted = notices.get(supplier(series.source))
        if noted and event.release_date <= datetime.fromtimestamp(noted[0], UTC).date():
            news[series.id] = f"Publisher notice: {noted[1]}"
    return news
