"""guildery_vpn — the VPN extension (`modules.json` id `vpn`): the console's TLS certificate (`bin/tls`) and the demo-link server (`bin/serve-demo`).

It depends on `guildery` (core), never the other way round. What stays in core is the access judge (`guildery.api.access`, `service.remote_audit`):
the gateway enforces it whether or not this extension is installed.
"""
