#!/usr/bin/env bash
# tls — the console's HTTPS (proposal 2026-10-03-d51): a local certificate
# authority, created once, signs the console's server certificate.
# Usage: tls          create what is missing: the authority (runtime/tls/ca.key,
#                     ca.crt; P-256, 10 years) and the server certificate
#                     (CONSOLE_TLS_CERT, CONSOLE_TLS_KEY; 397 days)
#        tls renew    sign a new server certificate with the same authority
#                     (nothing to redo on the devices)
# For the LAN IP, the host name, <host>.local, localhost (and STACK_HOST, the
# name `bin/console url` prints when set). The console serves HTTPS when both
# files exist, from its next start. Keys 0600 under runtime/, never committed;
# ca.crt is public: the Director installs it once per device, the console
# serves it in clear at http://<host>:CONSOLE_PORT/ca.crt.
set -euo pipefail
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"

case "${1:-}" in "" | renew) ;; *) echo "usage: tls [renew]" >&2; exit 2 ;; esac
dir="$GUILDERY_HOME/runtime/tls"
crt="$CONSOLE_TLS_CERT" key="$CONSOLE_TLS_KEY"
umask 077
mkdir -p "$dir" "$(dirname "$crt")" "$(dirname "$key")"
ec=(-newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -sha256)
ossl() { local e; e=$(openssl "$@" 2>&1 >/dev/null) || { printf '%s\n' "$e" >&2; return 1; }; }   # errors only

if command -v ip >/dev/null; then
  ip=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' || true)
else   # no iproute2 (macOS): the address of the interface that routes out
  iface=$(route -n get 1.1.1.1 2>/dev/null | awk '/interface:/ { print $2 }' || true)
  ip=$([ -z "$iface" ] || ipconfig getifaddr "$iface" 2>/dev/null || true)
fi
host=$(hostname)
san="DNS:$host,DNS:$host.local,DNS:localhost${ip:+,IP:$ip}"
if [[ -n "$STACK_HOST" && ",$san," != *":$STACK_HOST,"* ]]; then
  [[ "$STACK_HOST" =~ ^[0-9.]+$ ]] && san+=",IP:$STACK_HOST" || san+=",DNS:$STACK_HOST"
fi

# the console v2 (loopback checks) and the names in CONSOLE_HOSTS (spaces or commas): renew, nothing to redo on the devices
[[ ",$san," == *",IP:127.0.0.1,"* ]] || san+=",IP:127.0.0.1"
for h in $(printf "%s" "${CONSOLE_HOSTS:-}" | tr "," " "); do
  [[ ",$san," == *",DNS:$h,"* || ",$san," == *",IP:$h,"* ]] && continue
  [[ "$h" =~ ^[0-9.]+$ ]] && san+=",IP:$h" || san+=",DNS:$h"
done

if [[ ! -e "$dir/ca.key" ]]; then
  ossl req -x509 "${ec[@]}" -days 3650 -subj "/CN=Guildery local CA ($host)" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -keyout "$dir/ca.key" -out "$dir/ca.crt"
  chmod 644 "$dir/ca.crt"
  echo "Autorité créée : $dir/ca.crt"
elif [[ ! -s "$dir/ca.crt" ]]; then
  echo "tls: $dir/ca.key sans ca.crt : retirer $dir pour repartir de zéro (chaque appareil réinstalle)" >&2
  exit 1
fi

if [[ "${1:-}" == renew || ! -s "$crt" || ! -s "$key" ]]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  ossl req -new "${ec[@]}" -subj "/CN=${ip:-$host}" -keyout "$tmp/key" -out "$tmp/csr"
  printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=%s\n' \
    "$san" >"$tmp/ext"
  ossl x509 -req -in "$tmp/csr" -CA "$dir/ca.crt" -CAkey "$dir/ca.key" -set_serial "0x$(openssl rand -hex 16)" \
    -days 397 -sha256 -extfile "$tmp/ext" -out "$tmp/crt"
  chmod 644 "$tmp/crt"
  mv "$tmp/key" "$key"
  mv "$tmp/crt" "$crt"
  echo "Certificat serveur signé : $crt ($san)"
  echo "La console le prend à son prochain démarrage : systemctl --user restart guildery-console guildery-console2"
fi

echo "Valable jusqu'au $(openssl x509 -enddate -noout -in "$crt" | cut -d= -f2) ; renouveler : bin/tls renew"
url="http://${STACK_HOST:-${ip:-localhost}}:$CONSOLE_PORT/ca.crt"
cat <<EOF

Installer l'autorité une fois par appareil (sinon la console est bloquée en HTTPS).
Récupérer $url (servi en clair, sans connexion) ou $dir/ca.crt, puis :
- Chrome (poste) : Paramètres › Confidentialité et sécurité › Sécurité › Gérer les
  certificats › Autorités › Importer, cocher « identifier les sites Web ».
  Sous Linux, au choix : certutil -d sql:\$HOME/.pki/nssdb -A -t C,, -n guildery -i ca.crt
- Firefox : Paramètres › Vie privée et sécurité › Certificats › Afficher les
  certificats › Autorités › Importer, cocher « identifier des sites web ».
- Android : Paramètres › Sécurité › Chiffrement et identifiants › Installer un
  certificat › Certificat CA, choisir le fichier téléchargé.
- iOS : ouvrir le lien dans Safari, Réglages › Général › VPN et gestion de
  l'appareil › installer le profil, puis Réglages › Général › Informations ›
  Réglages des certificats › activer la confiance totale pour « Guildery local CA ».
EOF
