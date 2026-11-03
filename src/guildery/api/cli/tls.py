"""bin/tls's entry point: the console's HTTPS, a local authority and the server certificate it signs (the work is
`guildery.service.tls.Tls`; the texts are the bash script's).

  tls          create what is missing: the authority (runtime/tls/ca.key, ca.crt) and the server certificate
               (CONSOLE_TLS_CERT, CONSOLE_TLS_KEY)
  tls renew    sign a new server certificate with the same authority (nothing to redo on the devices)

Exit 0 done; 1 openssl failed or the authority is half made; 2 usage."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

from guildery.repository.settings import Settings
from guildery.service.tls import Report, Tls, TlsError


def run(argv: list) -> "tuple[int, str, str]":
    """The real `run`: (127, "", "") for a command that does not exist."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return 127, "", ""
    return p.returncode, p.stdout, p.stderr


def _instructions(url: str, ca_dir: Path) -> str:
    return f"""
Installer l'autorité une fois par appareil (sinon la console est bloquée en HTTPS).
Récupérer {url} (servi en clair, sans connexion) ou {ca_dir}/ca.crt, puis :
- Chrome (poste) : Paramètres › Confidentialité et sécurité › Sécurité › Gérer les
  certificats › Autorités › Importer, cocher « identifier les sites Web ».
  Sous Linux, au choix : certutil -d sql:$HOME/.pki/nssdb -A -t C,, -n guildery -i ca.crt
- Firefox : Paramètres › Vie privée et sécurité › Certificats › Afficher les
  certificats › Autorités › Importer, cocher « identifier des sites web ».
- Android : Paramètres › Sécurité › Chiffrement et identifiants › Installer un
  certificat › Certificat CA, choisir le fichier téléchargé.
- iOS : ouvrir le lien dans Safari, Réglages › Général › VPN et gestion de
  l'appareil › installer le profil, puis Réglages › Général › Informations ›
  Réglages des certificats › activer la confiance totale pour « Guildery local CA »."""


def main(argv: Sequence[str], *, home: Path | str, tls: Optional[Tls] = None) -> int:
    if list(argv) not in ([], ["renew"]):
        print("usage: tls [renew]", file=sys.stderr)
        return 2
    settings = Settings.load(home)
    g = settings.get
    state = Path(g("GUILDERY_HOME") or home)
    old = os.umask(0o077)   # the keys: 0600 whatever the caller's umask
    try:
        tls = tls or Tls(state / "runtime/tls", g("CONSOLE_TLS_CERT"), g("CONSOLE_TLS_KEY"), run=run,
                         stack_host=g("STACK_HOST"), console_hosts=g("CONSOLE_HOSTS"))
        try:
            report: Report = tls.issue(renew=bool(argv))
        except TlsError as e:
            print(e, file=sys.stderr)
            return 1
    finally:
        os.umask(old)
    if report.ca_created:
        print(f"Autorité créée : {report.ca_dir}/ca.crt")
    if report.issued:
        print(f"Certificat serveur signé : {g('CONSOLE_TLS_CERT')} ({report.san})")
        print("La console le prend à son prochain démarrage : systemctl --user restart guildery-console guildery-console2")
    print(f"Valable jusqu'au {report.expires} ; renouveler : bin/tls renew")
    print(_instructions(f"http://{report.host}:{g('CONSOLE_PORT') or '8905'}/ca.crt", report.ca_dir))
    return 0
