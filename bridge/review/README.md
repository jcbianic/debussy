# Decision review UI

`bin/review <request.json>` opens a batch of Director decisions in the browser.
Submitting writes the answers as md to `bridge/inbox/<ts>-director-decisions.md`.

`feedback-server.py` and `feedback.html` are debussy's feedback page, vendored
**unmodified** from `jcbianic/debussy@1c8d29c` (`skills/feedback/templates/`).
They are stdlib Python plus one HTML file, with no Nuxt app. Update them by
re-copying, never by editing, so they stay diffable against upstream.
`serve.py` wraps them without changes: it binds `$REVIEW_BIND:$REVIEW_PORT`
(default `0.0.0.0:8902`) and requires a per-session token.

## Request schema
Debussy's (`skills/feedback/SKILL.md`), plus one Guildery field the page ignores:
- `title`, `subtitle`, `comment_mode` (`always` = a note on every item)
- `actions[]`: `{id, label, icon, style, has_comment?}`. The Guildery uses
  `recommended` / `other` / `pushback`.
- `groups[].items[]`: `{id, ref, title, description, tags[], details}`
- `items[].options`: `{recommended: "…", other: "…"}` (Guildery only). The chosen
  option's text is copied into the md answer, so the inbox file stands on its own.

Example: `bridge/meetings/2026-09-24/decisions-v1.3.10.json`.

## Access
`bin/review` prints `http://<lan-ip>:8902/?t=<token>` (plus the Tailscale IP once
the host is logged in to Tailscale). Opening that link once sets a cookie, and the
token is removed from the URL. Without the token, every request gets a 403,
including the submit call. The token changes every run, and the server stops as
soon as answers are sent. `REVIEW_BIND=127.0.0.1` keeps it local.
It only listens on IPv4; the host's global IPv6 addresses are not bound.

## Demos
The console's Démos tab (and each PR/issue card) shows the media and notes here,
subfolders included except `src-*`. The file name links a demo to its ticket:
`pr-<n>-<what>.<ext>` (PR or issue number), `pr-<n>.md` for its note,
`release-<x.y.z>…` for a release-wide file; a subfolder is a collection.
