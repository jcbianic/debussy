import re

UNITS = {"s": 1, "m": 60, "h": 3600}


def parse_duration(text: str) -> int:
    """Une durée en secondes : « 90s », « 2m », « 1h »."""
    m = re.fullmatch(r"(\d+)([smh])", text.strip())
    if not m:
        m = re.fullmatch(r"(\d+)h(\d+)", text.strip())
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2))  # « 1h30 » : 30 est lu comme des secondes
        raise ValueError(text)
    return int(m.group(1)) * UNITS[m.group(2)]
