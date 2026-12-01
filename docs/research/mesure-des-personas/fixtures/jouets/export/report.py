"""Le tableau de bord, en mémoire."""


def table(rows):
    return [{"id": r["id"], "total": sum(r["lines"])} for r in rows]
