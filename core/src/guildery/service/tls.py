"""tls: the console's HTTPS (proposal 2026-10-03-d51): a local certificate authority, created once, signs the console's server
certificate. Keys 0600 under runtime/, never committed; ca.crt is public: the Director installs it once per device, the console
serves it in clear at http://<host>:CONSOLE_PORT/ca.crt.

  issue(renew)   create what is missing: the authority (<dir>/ca.key, ca.crt; P-256, 10 years) and the server certificate
                 (the console's cert and key; 397 days); with `renew`, sign a new server certificate with the same authority
                 (nothing to redo on the devices). The certificate names the LAN IP, the host name, <host>.local, localhost,
                 127.0.0.1 (the console v2's loopback checks), STACK_HOST (the name `bin/console url` prints) and the names of
                 CONSOLE_HOSTS (spaces or commas). The console serves HTTPS when both files exist, from its next start.

openssl and the network probes (`ip`, `route`, `ipconfig`) are `run(argv) -> (exit code, stdout, stderr)`; the files are
written where `ca_dir`, `cert` and `key` say. A failed openssl is a `TlsError` carrying its stderr.
"""
from __future__ import annotations

import os
import re
import secrets
import shutil
import socket
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from guildery.repository import command
from guildery.repository.settings import Settings

Run = Callable[[list], "tuple[int, str, str]"]
EC = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-sha256"]
NUMERIC = re.compile(r"[0-9.]+")


class TlsError(RuntimeError):
    """The step that failed, with what to say (openssl's own stderr, or the advice for a half-made authority)."""


@dataclass(frozen=True)
class Report:
    """What `issue` did: the authority created now, the server certificate signed now (`cert`, with the names it carries),
    its end date (openssl's `notAfter` text), the URL the console serves the authority's certificate at and the folder it
    lives in."""
    ca_created: bool
    issued: bool
    san: str
    expires: str
    url: str
    ca_dir: Path
    cert: Path


def _openssl_run(argv: list) -> "tuple[int, str, str]":
    a = command.run(argv)
    return a.code, a.out, a.err


class Tls:
    @classmethod
    def open(cls, home: Path | str, environ: Mapping[str, str] | None = None) -> "Tls":
        """The real thing for this home: the authority under runtime/tls/, the files and names guildery.conf says."""
        g = Settings.load(home, environ).get
        return cls(Path(g("GUILDERY_HOME") or home) / "runtime/tls", g("CONSOLE_TLS_CERT"), g("CONSOLE_TLS_KEY"),
                   run=_openssl_run, stack_host=g("STACK_HOST"), console_hosts=g("CONSOLE_HOSTS"), port=g("CONSOLE_PORT") or "8905")

    def __init__(self, ca_dir: Path | str, cert: Path | str, key: Path | str, *, run: Run, hostname: str | None = None,
                 stack_host: str = "", console_hosts: str = "", port: str = "8905",
                 chmod: Callable[[Path, int], None] = lambda p, m: p.chmod(m)):
        self._dir, self._crt, self._key = Path(ca_dir), Path(cert), Path(key)
        self._run, self._host = run, hostname or socket.gethostname()
        self._stack_host, self._console_hosts, self._port, self._chmod = stack_host, console_hosts, port, chmod

    def issue(self, renew: bool = False) -> Report:
        old = os.umask(0o077)   # the keys: 0600 whatever the caller's umask
        try:
            return self._issue(renew)
        finally:
            os.umask(old)

    def _issue(self, renew: bool) -> Report:
        for d in (self._dir, self._crt.parent, self._key.parent):
            d.mkdir(parents=True, exist_ok=True)
        ip = self._lan_ip()
        san = self._names(ip)
        ca_key, ca_crt = self._dir / "ca.key", self._dir / "ca.crt"
        created = False
        if not ca_key.exists():
            self._openssl("req", "-x509", *EC, "-days", "3650", "-subj", f"/CN=Guildery local CA ({self._host})",
                          "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign,cRLSign",
                          "-keyout", str(ca_key), "-out", str(ca_crt))
            self._chmod(ca_crt, 0o644)
            created = True
        elif not ca_crt.is_file() or ca_crt.stat().st_size == 0:
            raise TlsError(f"tls: {self._dir}/ca.key sans ca.crt : retirer {self._dir} pour repartir de zéro (chaque appareil réinstalle)")
        issued = renew or not _filled(self._crt) or not _filled(self._key)
        if issued:
            self._sign(ip, san, ca_crt, ca_key)
        code, out, _ = self._run(["openssl", "x509", "-enddate", "-noout", "-in", str(self._crt)])
        expires = out.strip().partition("=")[2] if code == 0 else ""
        return Report(created, issued, san, expires, f"http://{self._stack_host or ip or 'localhost'}:{self._port}/ca.crt",
                      self._dir, self._crt)

    def _sign(self, ip: str, san: str, ca_crt: Path, ca_key: Path) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="guildery-tls-"))
        try:
            self._openssl("req", "-new", *EC, "-subj", f"/CN={ip or self._host}", "-keyout", str(tmp / "key"), "-out", str(tmp / "csr"))
            (tmp / "ext").write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                                     f"extendedKeyUsage=serverAuth\nsubjectAltName={san}\n")
            self._openssl("x509", "-req", "-in", str(tmp / "csr"), "-CA", str(ca_crt), "-CAkey", str(ca_key),
                          "-set_serial", "0x" + secrets.token_hex(16), "-days", "397", "-sha256", "-extfile", str(tmp / "ext"),
                          "-out", str(tmp / "crt"))
            self._chmod(tmp / "crt", 0o644)
            shutil.move(str(tmp / "key"), self._key)
            shutil.move(str(tmp / "crt"), self._crt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _names(self, ip: str) -> str:
        san = f"DNS:{self._host},DNS:{self._host}.local,DNS:localhost" + (f",IP:{ip}" if ip else "")
        sh = self._stack_host
        if sh and f":{sh}," not in f",{san},":
            san += f",IP:{sh}" if NUMERIC.fullmatch(sh) else f",DNS:{sh}"
        if ",IP:127.0.0.1," not in f",{san},":
            san += ",IP:127.0.0.1"
        for h in self._console_hosts.replace(",", " ").split():
            if f",DNS:{h}," in f",{san}," or f",IP:{h}," in f",{san},":
                continue
            san += f",IP:{h}" if NUMERIC.fullmatch(h) else f",DNS:{h}"
        return san

    def _lan_ip(self) -> str:
        """The address the host routes out from: `ip -4 route get`, else (macOS) the interface `route -n get` names."""
        probe = self._run(["ip", "-4", "route", "get", "1.1.1.1"])
        if probe[0] != 127:   # iproute2 is there
            m = re.search(r" src ([0-9.]*)", probe[1])
            return m[1] if m and probe[0] == 0 else ""
        iface = re.search(r"interface:\s*(\S+)", self._run(["route", "-n", "get", "1.1.1.1"])[1])
        return self._run(["ipconfig", "getifaddr", iface[1]])[1].strip() if iface else ""

    def _openssl(self, *args: str) -> None:
        code, _, err = self._run(["openssl", *args])
        if code:
            raise TlsError(err.rstrip("\n"))


def _filled(p: Path) -> bool:
    try:
        return p.stat().st_size > 0
    except OSError:
        return False
