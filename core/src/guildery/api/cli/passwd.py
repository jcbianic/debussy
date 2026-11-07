"""bin/passwd's entry point: set the console's login (runtime/console.auth), what `bin/console passwd` did, so the console v2
needs nothing of the v1 (the work is `guildery.service.console_login.ConsoleLogin`; the texts are the v1's).

  passwd    asks the identifier (default director), then the password twice, hidden (getpass: never on the command line)

Exit 0 set (every device already logged in must log in again); 1 refused or given up (nothing written); 2 usage."""
from __future__ import annotations

import getpass
import sys
from pathlib import Path
from typing import Callable, Optional, Sequence

from guildery.domain import password as rule
from guildery.service.console_login import ConsoleLogin

USAGE = "usage: passwd   (no argument: the identifier and the password are asked, the password hidden)"


def main(argv: Sequence[str], *, home: Path | str, login: Optional[ConsoleLogin] = None,
         ask: Callable[[str], str] = input, hidden: Callable[[str], str] = getpass.getpass) -> int:
    if list(argv):
        print(USAGE, file=sys.stderr)   # never echo the arguments: one could be a password
        return 2
    try:
        user = ask(f"Identifiant [{rule.DEFAULT_USER}] : ").strip() or rule.DEFAULT_USER
        if why := rule.user_refusal(user):
            return _refuse(why)
        pw = hidden("Mot de passe : ")
        if why := rule.password_refusal(pw):
            return _refuse(why)
        if hidden("Encore une fois : ") != pw:
            return _refuse(rule.MISMATCH)
    except (EOFError, KeyboardInterrupt):
        print("\nAbandonné : rien n'a changé.", file=sys.stderr)
        return 1
    try:
        (login or ConsoleLogin.open(home)).set(user, pw)
    except ValueError as e:
        return _refuse(str(e))
    except OSError as e:
        return _refuse(f"Écriture impossible : {e.strerror or e}")
    print(f"Login enregistré pour « {user} ». Les appareils déjà connectés doivent se reconnecter.")
    return 0


def _refuse(why: str) -> int:
    print(why, file=sys.stderr)
    return 1
