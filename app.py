"""Velodrome lap timing: transponder crossings become lap times, speeds and a race dashboard.

A 250 m track timing loop reports one row per rider crossing (`Passes`), stamped to the
microsecond. Each completed lap is a row in `Laps`, whose computed columns look up the two
crossings that bound it with a `@pxt.query`, then derive the lap time, the speed and the
board display. The dashboard (`run.py report`) is plain `group_by()` queries over the current
rows: leaderboard, team table, personal-best progression, minute-by-minute traffic, and
photo finishes (two riders crossing on the same lap in the same whole second, told apart by the milliseconds).

    pxt schema update app.py velodrome
    python run.py seed
    python run.py report
"""

from __future__ import annotations

import pixeltable as pxt
import pixeltable.functions as pxtf

from udfs import lap_clock

TableModel = pxt.model_base()


class Riders(TableModel, name='riders'):
    rider_id = pxt.Column(type=pxt.String, primary_key=True)
    name: pxt.String
    team: pxt.String | None
    nation: pxt.String


class Sessions(TableModel, name='sessions'):
    session_id = pxt.Column(type=pxt.String, primary_key=True)
    name: pxt.String
    track_m: pxt.Int
    gun_at: pxt.Timestamp


class Passes(TableModel, name='passes'):
    """One transponder crossing of the finish line."""

    pass_id = pxt.Column(type=pxt.String, primary_key=True)
    session_id: pxt.String
    rider_id: pxt.String
    lap: pxt.Int
    crossed_at: pxt.Timestamp
    # Whole seconds and milliseconds of the crossing, as the board prints them.
    second = crossed_at.second
    millis = crossed_at.microsecond // 1000
    clock = crossed_at.strftime('%H:%M:%S')


@pxt.query
def crossing_at(session_id: str, rider_id: str, lap: int) -> pxt.Query:
    return (
        Passes.where((Passes.session_id == session_id) & (Passes.rider_id == rider_id) & (Passes.lap == lap))
        .select(Passes.crossed_at)
        .limit(1)
    )


@pxt.query
def track_length(session_id: str) -> pxt.Query:
    return Sessions.where(Sessions.session_id == session_id).select(Sessions.track_m).limit(1)


@pxt.query
def rider_team(rider_id: str) -> pxt.Query:
    return Riders.where(Riders.rider_id == rider_id).select(Riders.team).limit(1)


class Laps(TableModel, name='laps'):
    """One completed lap: from the crossing of lap N-1 to the crossing of lap N."""

    lap_id = pxt.Column(type=pxt.String, primary_key=True)
    session_id: pxt.String
    rider_id: pxt.String
    lap: pxt.Int
    end_at = crossing_at(session_id, rider_id, lap)
    start_at = crossing_at(session_id, rider_id, lap - 1)
    lap_s = end_at.seconds_since(start_at)
    track_m = track_length(session_id)
    kmh = 3.6 * track_m / lap_s
    board = lap_clock(lap_s)
    team = pxtf.coalesce(rider_team(rider_id), 'independent')
