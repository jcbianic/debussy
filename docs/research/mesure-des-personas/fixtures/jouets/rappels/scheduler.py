"""Ordonnanceur de rappels : un passage toutes les 15 minutes."""
from datetime import datetime, timedelta

PASSAGE = timedelta(minutes=15)


def due(reminders, now: datetime):
    return [r for r in reminders if r["at"] <= now]


def run_once(reminders, now: datetime, send):
    for r in due(reminders, now):
        send(r)
        reminders.remove(r)
