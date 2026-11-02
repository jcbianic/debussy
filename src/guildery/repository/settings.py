"""settings: the Guildery's configuration, read once.

guildery.conf is a bash file that every script used to source (a bash fork per
reader). This reads what it contains, without running bash: the top-level
`KEY=VALUE` assignments (several per line, double or single quotes, `$VAR`,
`${VAR}`, `${VAR:-default}`, `${VAR-default}`, comments, multi-line values, the
`$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)` idiom for the file's own folder),
in file order, an environment variable winning where the file says `${X:-...}`.
Compound statements (`if`, `case`, functions) are skipped, except the three the
Guildery's own settings depend on, which are done here, in the file's order:

  1. operating/workers.json over the pool/auto/build defaults (the block after W_HARD),
  2. the instance resolution (GUILDERY_INSTANCE, INSTANCE_DIR: the block after
     GUILDERY_INSTANCE), then the instance's instance.conf, sourced just before
     SECRETS_FILE so it overrides what is above,
  3. ROSTER's fallback to the engine's roster.

4. the Director's budget instruction (operating/budget.json, valid until its own
   `until`) over the weekly and five-hour caps, the drive period and the pool,
5. DRIVE_MAX_WORKERS, which the conf's pool_counts() computes from the files of
   runtime/pool/improve/ (a live pid each) and runtime/improve-queue/.

Not read: the secrets file and the shell functions. The operating/ JSON files are
handed over raw by `operating()`.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ASSIGN_LINE = re.compile(r"[ \t]*[A-Za-z_][A-Za-z0-9_]*=")
_OPENER = re.compile(r"[ \t]*(if|for|while|until|case)\b")
_CLOSER = re.compile(r"[ \t]*(fi|done|esac)\b")
_ENDS_CLOSED = re.compile(r"[;\s](fi|done|esac)[ \t]*(#.*)?$")
_FUNCTION = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\(\)[ \t]*\{")
_OWN_FOLDER = re.compile(r'cd\s+"\$\(dirname\s+"\$\{BASH_SOURCE\[0\]\}"\)"\s+&&\s+pwd')
_INSTANCE_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
_DIGITS = re.compile(r"[0-9]+")
_DECIMAL = re.compile(r"[0-9]+(\.[0-9]+)?")


class _Unsupported(Exception):
    """A construct this reader does not interpret (a command, an odd expansion)."""


class Settings:
    """guildery.conf of one home, its instance.conf and operating/*.json, read once."""

    def __init__(self, home: Path, values: dict[str, str], environ: Mapping[str, str]):
        self._home = home
        self._values = values
        self._environ = environ
        self._operating: dict[str, Any] = {}

    @classmethod
    def load(cls, home: Path | str, environ: Mapping[str, str] | None = None, now: float | None = None) -> "Settings":
        """Read `home`/guildery.conf as `. guildery.conf` would set its variables, the
        instance's instance.conf included. `environ` (default os.environ) is what
        `${X:-default}` and `$HOME` see, `now` (epoch seconds, default the clock) is what a budget instruction's
        `until` is compared with. An invalid GUILDERY_INSTANCE, or one with no
        instance.conf and no legacy instance/, is a ValueError; a missing guildery.conf
        sets nothing, as the file's own exit 1."""
        home = Path(home)
        reader = _Reader(home, dict(os.environ if environ is None else environ), time.time() if now is None else now)
        try:
            text = (home / "guildery.conf").read_text()
        except OSError:
            text = ""   # `. missing` fails and sets nothing: the environment alone answers
        reader.run(text, home)
        return cls(home, reader.values, reader.environ)

    def get(self, key: str, default: str = "") -> str:
        """The value of `key` as the sourced file leaves it; the environment's when
        the file never sets it; `default` when neither does."""
        if key in self._values:
            return self._values[key]
        return self._environ.get(key, default)

    def number(self, key: str, default: float = 0) -> float:
        """`key` as a number (an int when it reads as one); `default` when unset or not a number."""
        raw = self.get(key).strip()
        if _DIGITS.fullmatch(raw):
            return int(raw)
        if _DECIMAL.fullmatch(raw):
            return float(raw)
        return default

    def words(self, key: str) -> list[str]:
        """`key` split on whitespace, as `for x in $KEY` does."""
        return self.get(key).split()

    def operating(self, name: str) -> Any:
        """operating/<name>.json of the home, raw (read once); None when absent or not JSON.
        The domain types it later."""
        if name not in self._operating:
            try:
                self._operating[name] = json.loads((self._home / "operating" / f"{name}.json").read_text())
            except (OSError, ValueError):
                self._operating[name] = None
        return self._operating[name]

    def cache_env(self) -> dict[str, str]:
        """What guildery.conf exports to keep caches and scratch off the system
        partition (TMPDIR, UV_CACHE_DIR, …): {} when GUILDERY_CACHE's parent folder is
        missing or its subfolders cannot be created, the tools then keep ~/.cache and /tmp."""
        cache = self.get("GUILDERY_CACHE")
        if not cache or not Path(cache).parent.is_dir():
            return {}
        try:
            for sub in ("tmp", "uv", "yarn", "npm", "ms-playwright", "node-compile-cache", "xdg"):
                (Path(cache) / sub).mkdir(parents=True, exist_ok=True)
        except OSError:
            return {}
        if not os.access(Path(cache) / "tmp", os.W_OK):
            return {}
        c = cache
        return {"GUILDERY_CACHE": c, "TMPDIR": f"{c}/tmp", "UV_CACHE_DIR": f"{c}/uv", "YARN_CACHE_FOLDER": f"{c}/yarn",
                "npm_config_cache": f"{c}/npm", "PLAYWRIGHT_BROWSERS_PATH": f"{c}/ms-playwright",
                "NODE_COMPILE_CACHE": f"{c}/node-compile-cache", "XDG_CACHE_HOME": f"{c}/xdg"}


class _Reader:
    """The sourcing itself: statements in file order, values in `values`."""

    def __init__(self, home: Path, environ: dict[str, str], now: float):
        self.home = home
        self.environ = environ
        self.now = now
        self._functions: set[str] = set()
        self.values: dict[str, str] = {}
        self._after = {"GUILDERY_INSTANCE": self._resolve_instance, "W_HARD": self._workers,
                       "ROSTER": self._roster, "BUDGET_EAGER": self._budget}
        self._before = {"SECRETS_FILE": self._instance_conf}

    # ------------------------------------------------------------ statements

    def run(self, text: str, own_folder: Path) -> None:
        self._own_folder = own_folder
        pos, n = 0, len(text)
        while pos < n:
            eol = text.find("\n", pos)
            eol = n if eol < 0 else eol
            line = text[pos:eol]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                pos = eol + 1
            elif _ASSIGN_LINE.match(line):
                pos = self._assignments(text, pos)
            elif _OPENER.match(line):
                pos = self._skip_block(text, pos)
            elif _FUNCTION.match(line):
                self._functions.add(line.split("(")[0].strip())
                end = re.compile(r"^\}", re.M).search(text, eol + 1)
                pos = text.find("\n", end.end()) + 1 if end else n
                pos = pos if pos > 0 else n
            else:
                if stripped == "pool_counts" and "pool_counts" in self._functions:
                    self.pool_counts()   # the conf calls its own function once, after defining it
                pos = self._skip_command(text, pos)

    def _skip_command(self, text: str, pos: int) -> int:
        """Past one command line, its backslash continuations included."""
        while True:
            eol = text.find("\n", pos)
            if eol < 0:
                return len(text)
            if not text[pos:eol].rstrip().endswith("\\"):
                return eol + 1
            pos = eol + 1

    def _skip_block(self, text: str, pos: int) -> int:
        depth = 0
        while pos < len(text):
            eol = text.find("\n", pos)
            eol = len(text) if eol < 0 else eol
            line = text[pos:eol]
            if _OPENER.match(line):
                depth += 0 if _ENDS_CLOSED.search(line) else 1
            elif _CLOSER.match(line):
                depth -= 1
            pos = eol + 1
            if depth <= 0:
                return pos
        return len(text)

    def _assignments(self, text: str, pos: int) -> int:
        """One statement of `NAME=value` words (and `;`), each set as read, as bash
        does for an assignment-only command. A statement this reader cannot
        interpret (`X=1 cmd` sets X for cmd only, `X=$(date)`) sets nothing."""
        n = len(text)
        before = dict(self.values)
        try:
            while True:
                while pos < n and text[pos] in " \t":
                    pos += 1
                m = _NAME.match(text, pos)
                if not m or text[m.end():m.end() + 1] != "=":
                    break
                name = m.group(0)
                value, pos = self._scan(text, m.end() + 1, in_dq=False, stop=" \t\n;")
                self._set(name, value)
                if pos < n and text[pos] == ";":
                    pos += 1
            while pos < n and text[pos] in " \t":
                pos += 1
            if pos < n and text[pos] not in "\n#":
                raise _Unsupported("trailing command")
        except _Unsupported:
            self.values.clear()
            self.values.update(before)
            return self._skip_command(text, pos)
        eol = text.find("\n", pos)
        return n if eol < 0 else eol + 1

    def _set(self, name: str, value: str) -> None:
        if name in self._before:
            self._before[name]()
        self.values[name] = value
        if name in self._after:
            self._after[name]()

    # ------------------------------------------------------------- expansion

    def _lookup(self, name: str) -> str | None:
        if name in self.values:
            return self.values[name]
        return self.environ.get(name)

    def _scan(self, s: str, i: int, in_dq: bool, stop: str) -> tuple[str, int]:
        """The expansion of `s` from `i` up to an unquoted char of `stop` (or the end)."""
        out: list[str] = []
        n = len(s)
        while i < n:
            c = s[i]
            if c in stop and not (in_dq and c != '"'):
                break
            if c == "\\":
                nxt = s[i + 1] if i + 1 < n else ""
                if in_dq and nxt not in '$"\\`\n':
                    out.append(c)
                    i += 1
                elif nxt == "\n":
                    i += 2
                else:
                    out.append(nxt)
                    i += 2
            elif c == "'" and not in_dq:
                j = s.find("'", i + 1)
                if j < 0:
                    raise _Unsupported("open quote")
                out.append(s[i + 1:j])
                i = j + 1
            elif c == '"' and not in_dq:
                value, i = self._scan(s, i + 1, True, '"')
                if i >= n or s[i] != '"':
                    raise _Unsupported("open quote")
                out.append(value)
                i += 1
            elif c == "$":
                value, i = self._dollar(s, i, in_dq)
                out.append(value)
            elif c == "`" or (not in_dq and c in "&|<>()"):
                raise _Unsupported(c)
            else:
                out.append(c)
                i += 1
        return "".join(out), i

    def _dollar(self, s: str, i: int, in_dq: bool) -> tuple[str, int]:
        nxt = s[i + 1:i + 2]
        if nxt == "{":
            j = _match(s, i + 1)
            inner = s[i + 2:j]
            m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)(?:(:?-)(.*))?", inner, re.S)
            if not m:
                raise _Unsupported("expansion ${" + inner + "}")
            name, op, default = m.groups()
            val = self._lookup(name)
            if op and (val is None or (op == ":-" and val == "")):
                val, _ = self._scan(default, 0, in_dq, "")
            return val or "", j + 1
        if nxt == "(":
            j = _match(s, i + 1)
            if _OWN_FOLDER.fullmatch(s[i + 2:j].strip()):
                return str(self._own_folder), j + 1
            raise _Unsupported("command substitution")
        m = _NAME.match(s, i + 1)
        if m:
            return self._lookup(m.group(0)) or "", m.end()
        if nxt and (nxt.isdigit() or nxt in "$?!@*#-"):
            raise _Unsupported("special parameter")
        return "$", i + 1

    # ----------------------------------------------- the file's own compound parts

    def _resolve_instance(self) -> None:
        """The block after GUILDERY_INSTANCE: which folder is the instance's."""
        inst = self.values["GUILDERY_INSTANCE"]
        core = Path(self.values.get("CORE_DIR", str(self.home)))
        if inst and not _INSTANCE_ID.fullmatch(inst):
            raise ValueError(f"guildery.conf: invalid GUILDERY_INSTANCE '{inst}' (want [a-z0-9][a-z0-9-]*)")
        if inst and (core / "instances" / inst / "instance.conf").is_file():
            instance_dir = core / "instances" / inst
        else:
            instance_dir = core / "instance"
            if not (instance_dir / "instance.conf").is_file():
                if inst:
                    raise ValueError(f"guildery.conf: GUILDERY_INSTANCE '{inst}' has no {core}/instances/{inst}/instance.conf "
                                     "and no legacy instance/ applies")
                instance_dir = core
        self.values["INSTANCE_DIR"] = str(instance_dir)

    def _roster(self) -> None:
        if not Path(self.values["ROSTER"]).is_file():
            self.values["ROSTER"] = str(Path(self.values.get("GUILDERY_HOME", str(self.home))) / "departments/roster.json")

    def _instance_conf(self) -> None:
        """`[ -f "${GUILDERY_INSTANCE_CONF:-$INSTANCE_DIR/instance.conf}" ] && . that`."""
        path = Path(self._lookup("GUILDERY_INSTANCE_CONF") or "") if self._lookup("GUILDERY_INSTANCE_CONF") \
            else Path(self.values.get("INSTANCE_DIR", "")) / "instance.conf"
        if path.is_file():
            sub = _Reader(self.home, self.environ, self.now)
            sub.values = self.values
            sub._after, sub._before = {}, {}
            sub.run(path.read_text(), self._own_folder)

    def _workers(self) -> None:
        """operating/workers.json over the pool, drive, auto and build defaults, as the
        conf's own block does (a value that does not fit its rule is ignored), then the
        improve share kept under the pool."""
        v = self.values
        try:
            w = json.loads(Path(v.get("WORKERS_FILE", "")).read_text())
        except (OSError, ValueError):
            w = None
        if isinstance(w, dict):
            b = w.get("build") if isinstance(w.get("build"), dict) else {}
            pool, improve, wmax = _sh(w.get("pool")), _sh(w.get("improve")), _sh(w.get("max_workers"))
            drive, auto, auto_max = _sh(w.get("drive_every_min")), _sh(w.get("auto")), _sh(w.get("auto_max"))
            model, effort, alert = _sh(b.get("model")), _sh(b.get("effort")), _sh(b.get("alert_usd"))
            hard = (_sh(b.get("hard_usd")) or "never") if "hard_usd" in b else ""
            v.update(W_POOL=pool, W_IMPROVE=improve, W_MAX=wmax, W_DRIVE=drive, W_AUTO=auto, W_AUTO_MAX=auto_max,
                     W_MODEL=model, W_EFFORT=effort, W_ALERT=alert, W_HARD=hard)
            if _DIGITS.fullmatch(pool) and 1 <= int(pool) <= 24:
                v["POOL_MAX"] = pool
                if _DIGITS.fullmatch(improve) and int(improve) < int(pool):
                    v["IMPROVE_MAX"] = improve
            elif pool == "" and _DIGITS.fullmatch(wmax) and 1 <= int(wmax) <= 24:
                v["POOL_MAX"], v["IMPROVE_MAX"] = str(min(int(wmax) + 3, 24)), "3"
            if (m := re.fullmatch(r"0*([1-9][0-9]{0,2})", drive)) and int(m.group(1)) <= 120:
                v["DRIVE_EVERY_MIN"] = m.group(1)
            if auto in ("off", "idle", "on"):
                v["AUTO_MODE"] = auto
            if re.fullmatch(r"[1-9][0-9]?", auto_max) and int(auto_max) <= int(v["POOL_MAX"]) - int(v["IMPROVE_MAX"]):
                v["AUTO_MAX"] = auto_max
            if model in ("scout", "default", "slow"):
                v["BUILD_MODEL"] = model
            if effort in ("low", "medium", "high", "xhigh", "max"):
                v["BUILD_EFFORT"] = effort
            if _DECIMAL.fullmatch(alert):
                v["BUILD_ALERT_USD"] = alert
            if hard == "never":
                v["BUILD_HARD_USD"] = ""
            elif _DECIMAL.fullmatch(hard):
                v["BUILD_HARD_USD"] = hard
        if not int(v["IMPROVE_MAX"]) < int(v["POOL_MAX"]):
            v["IMPROVE_MAX"] = str(int(v["POOL_MAX"]) - 1)

    def _budget(self) -> None:
        """operating/budget.json: each level (week, five_hour) counts until its own `until`."""
        v = self.values
        try:
            b = json.loads(Path(v.get("BUDGET_FILE", "")).read_text())
        except (OSError, ValueError):
            return
        if not isinstance(b, dict):
            return

        def live(level: Any) -> dict:
            if not isinstance(level, dict):
                return {}
            try:
                until = datetime.strptime(re.sub(r"\.[0-9]+", "", str(level.get("until") or "")), "%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                return {}
            return level if until.replace(tzinfo=timezone.utc).timestamp() > self.now else {}

        w, f = live(b.get("week")), live(b.get("five_hour"))
        v.update(BUDGET_WEEK=_sh(w.get("mode")), BUDGET_WEEK_UNTIL=_sh(w.get("until")), BUDGET_WEEK_CAP=_sh(w.get("cap_pct")),
                 BUDGET_5H=_sh(f.get("mode")), BUDGET_5H_UNTIL=_sh(f.get("until")), BUDGET_5H_CAP=_sh(f.get("cap_pct")),
                 BUDGET_WORKERS=_sh(b.get("max_workers")))
        if v["BUDGET_WEEK"] == "burn":
            v.update(BUDGET_NO_PACE="1", WEEKLY_HARD_PCT="99", BUDGET_EAGER="1")
        elif v["BUDGET_WEEK"] == "frugal" and _DIGITS.fullmatch(v["BUDGET_WEEK_CAP"]):
            v["WEEKLY_HARD_PCT"] = v["BUDGET_WEEK_CAP"]
        if v["BUDGET_5H"] == "burn":
            v["BUDGET_EAGER"] = "1"
        elif v["BUDGET_5H"] == "frugal":
            if not _DIGITS.fullmatch(v["BUDGET_5H_CAP"]):
                v["BUDGET_5H_CAP"] = v.get("FIVE_HOUR_FRUGAL_PCT", "")
            v["FIVE_HOUR_HOLD_PCT"] = str(min(int(v["BUDGET_5H_CAP"]), int(v["FIVE_HOUR_HOLD_PCT"])))
        if v["BUDGET_WEEK"] == "frugal":
            v.update(DRIVE_EVERY_MIN="100000", BUDGET_EAGER="")
        elif v["BUDGET_EAGER"]:
            v["DRIVE_EVERY_MIN"] = str(min(int(v["DRIVE_EVERY_MIN"]), 10))
            if _DIGITS.fullmatch(v["BUDGET_WORKERS"]) and int(v["BUDGET_WORKERS"]) >= 1:
                v["POOL_MAX"] = v["BUDGET_WORKERS"]
            if not int(v["IMPROVE_MAX"]) < int(v["POOL_MAX"]):
                v["IMPROVE_MAX"] = str(int(v["POOL_MAX"]) - 1)
            v["AUTO_MAX"] = str(max(int(v["AUTO_MAX"]), 3))

    def pool_counts(self) -> None:
        """The conf's pool_counts(): IMPROVE_RUNNING, IMPROVE_QUEUED and DRIVE_MAX_WORKERS."""
        v = self.values
        running = queued = 0
        pool, queue = Path(v.get("POOL_IMPROVE_DIR", "")), Path(v.get("IMPROVE_QUEUE_DIR", ""))
        for f in pool.glob("*") if v.get("POOL_IMPROVE_DIR") else ():
            try:
                os.kill(int(f.name), 0)
                running += 1
            except (OSError, ValueError, OverflowError):
                pass
        for f in queue.glob("*") if v.get("IMPROVE_QUEUE_DIR") else ():
            queued += f.is_file()
        pool_max, improve_max = int(v.get("POOL_MAX") or 0), int(v.get("IMPROVE_MAX") or 0)
        free = pool_max - improve_max if queued else pool_max - running
        v.update(IMPROVE_RUNNING=str(running), IMPROVE_QUEUED=str(queued), DRIVE_MAX_WORKERS=str(max(free, 0)))


def _sh(x: Any) -> str:
    """jq's `(. // "") | tostring`."""
    if x is None or x is False:
        return ""
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    if isinstance(x, (dict, list)):
        return json.dumps(x, separators=(",", ":"))
    return str(x).lower() if x is True else str(x)


def _match(s: str, i: int) -> int:
    """The index of the bracket closing the `{` or `(` at `s[i]`, quotes and nested expansions skipped."""
    open_c = s[i]
    close_c = {"{": "}", "(": ")"}[open_c]
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            if j < 0:
                break
            i = j + 1
            continue
        if c == '"':
            i = _skip_dq(s, i)
            continue
        if c == "$" and s[i + 1:i + 2] in ("{", "("):
            i = _match(s, i + 1) + 1
            continue
        if c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise _Unsupported("unbalanced bracket")


def _skip_dq(s: str, i: int) -> int:
    """The index just past the double-quoted string opening at `s[i]`."""
    i += 1
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
        elif c == '"':
            return i + 1
        elif c == "$" and s[i + 1:i + 2] in ("{", "("):
            i = _match(s, i + 1) + 1
        else:
            i += 1
    raise _Unsupported("open quote")
