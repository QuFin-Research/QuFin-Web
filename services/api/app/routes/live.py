"""The live feed: each new figure is sent to open pages as it is stored (server-sent events).

The loaders write to the database from their own processes, so this reads the arrivals table once a
second rather than being told. A connection ends after `STREAM_SECONDS`; the browser reconnects by
itself and says which arrival it saw last, so nothing is missed and no server restart waits on it.
"""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.schemas.taxonomy import LiveFigure
from app.stores import arrivals
from app.stores.db import as_utc, get_session

router = APIRouter(prefix="/v1/macro", tags=["live"])

POLL_SECONDS = 1.0
STREAM_SECONDS = 55.0
RECONNECT_MS = 500


@router.get("/calendar/stream")
async def stream_calendar(
    request: Request,
    last_event_id: Annotated[str | None, Header()] = None,
    after: Annotated[int | None, Query(ge=0, description="Send arrivals after this id")] = None,
) -> StreamingResponse:
    """Figures as they arrive, as `figure` events. Without a starting id, only what arrives from
    now on."""
    provider = contextmanager(request.app.dependency_overrides.get(get_session, get_session))
    start = int(last_event_id) if last_event_id and last_event_id.isdigit() else after

    def read(last: int | None) -> tuple[int, list[LiveFigure]]:
        with provider() as session:
            if last is None:
                return arrivals.latest_id(session), []
            found = [
                LiveFigure(
                    id=row.id,
                    series_id=row.series_id,
                    period=row.period,
                    value=row.value,
                    first_observed_at=as_utc(row.first_observed_at),
                    delay_seconds=arrivals.delay_seconds(row.first_observed_at, due),
                )
                for row, due in arrivals.after(session, last)
            ]
            return (found[-1].id if found else last), found

    async def events() -> AsyncIterator[str]:
        last, began = start, time.monotonic()
        yield f"retry: {RECONNECT_MS}\n\n"
        while True:
            last, figures = await run_in_threadpool(read, last)
            for figure in figures:
                body = figure.model_dump_json(by_alias=True)
                yield f"id: {figure.id}\nevent: figure\ndata: {body}\n\n"
            if not figures:  # keeps the id with the browser and the connection open
                yield f"id: {last}\n: waiting\n\n"
            if time.monotonic() - began >= STREAM_SECONDS or await request.is_disconnected():
                return
            await asyncio.sleep(POLL_SECONDS)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
