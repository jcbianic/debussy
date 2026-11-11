"""model: the Queue brick's words, pure: the states a job goes through and the bounds of what the Director will set (ADR 0050).

    STATES           queued → running → done, or cancelled or expired (a job that waited is cancelled; one that ran too long is expired)
    CAP_*            how many jobs run at once: 1 by default, 1 to 8
    TIMEOUT_DEFAULT  how long a job may run, in seconds: 30 minutes"""

from __future__ import annotations

from typing import Literal

type State = Literal["queued", "running", "done", "cancelled", "expired"]

STATES: tuple[State, ...] = ("queued", "running", "done", "cancelled", "expired")
CAP_DEFAULT, CAP_MIN, CAP_MAX = 1, 1, 8
TIMEOUT_DEFAULT = 30 * 60
