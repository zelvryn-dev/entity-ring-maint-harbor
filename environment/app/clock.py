# SPDX-License-Identifier: MIT
"""Deterministic monotonic VirtualClock with America/New_York DST support."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY_TZ = ZoneInfo("America/New_York")
DEFAULT_CLOCK_ISO = "2026-03-08T08:00:00+00:00"


def parse_iso_utc(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class VirtualClock:
    """Monotonic virtual clock isolated from host wall-clock drift."""

    def __init__(self, initial_iso: str | None = None) -> None:
        raw = initial_iso or os.environ.get("ENTITY_RING_CLOCK_ISO", DEFAULT_CLOCK_ISO)
        self._current_utc = parse_iso_utc(raw)

    def now_utc(self) -> datetime:
        return self._current_utc

    def now_ny(self) -> datetime:
        return self._current_utc.astimezone(NY_TZ)

    def advance_seconds(self, seconds: int | float) -> datetime:
        if seconds < 0:
            raise ValueError("VirtualClock cannot move backwards")
        self._current_utc = self._current_utc + timedelta(seconds=float(seconds))
        return self._current_utc

    def set_utc(self, target_utc: datetime, *, allow_reset: bool = False) -> datetime:
        if target_utc.tzinfo is None:
            raise ValueError("target_utc must be timezone-aware")
        norm = target_utc.astimezone(timezone.utc)
        if not allow_reset and norm < self._current_utc:
            raise ValueError("VirtualClock monotonicity violated")
        self._current_utc = norm
        return self._current_utc

    def set_iso(self, raw_iso: str, *, allow_reset: bool = False) -> datetime:
        return self.set_utc(parse_iso_utc(raw_iso), allow_reset=allow_reset)


_CLOCK = VirtualClock()


def get_clock() -> VirtualClock:
    return _CLOCK
