"""UDFs for the velodrome lap-timing app (pure Python, no table imports)."""

from __future__ import annotations

import pixeltable as pxt


@pxt.udf
def lap_clock(seconds: float) -> str:
    """Format a lap time the way a timing board shows it: `m:ss.fff`, or `ss.fff` under a minute."""
    millis = round(seconds * 1000)
    minutes, rest = divmod(millis, 60_000)
    secs, ms = divmod(rest, 1000)
    return f'{minutes}:{secs:02d}.{ms:03d}' if minutes else f'{secs}.{ms:03d}'
