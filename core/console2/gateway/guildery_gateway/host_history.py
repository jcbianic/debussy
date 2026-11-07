"""GET /api/host/history : l'historique de la charge de la machine (page Machine). 24 h et 7 j : les relevés de runtime/host-samples.jsonl
(un toutes les 5 min, bin/observe) ; 30 j : les événements horaires `host.sample` des 31 derniers jours du journal. Lecture seule, un dict simple."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

PERIODS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}


def _lines(path: Path):
    try:
        text = path.read_text()
    except OSError:
        return
    for line in text.splitlines():
        try:
            row = json.loads(line)
            at = datetime.fromisoformat(row["ts"])
        except (ValueError, KeyError, TypeError):
            continue
        yield (at if at.tzinfo else at.replace(tzinfo=timezone.utc)), row


def history(home: Path, period: str, now: datetime) -> dict:
    fine = period != "30d"
    files = [home / "runtime/host-samples.jsonl"] if fine else sorted((home / "memory/log/events").glob("*.jsonl"))[-31:]
    since = now - PERIODS[period]
    rows = sorted([(at, row) for f in files for at, row in _lines(f)
                  if at >= since and (fine or row.get("kind") == "host.sample")], key=lambda r: r[0])
    points = [{"at": row["ts"], **{k: v for k, v in row.items() if k not in ("ts", "kind")}} for _, row in rows]
    return {"period": period, "source": "fine" if fine else "hourly", "stepS": 300 if fine else 3600,
            "since": points[0]["at"] if points else None, "points": points}
