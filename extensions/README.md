# Extensions

An extension is something Debussy can do for you that you may not want: optional, added or removed without touching the core. Here
an extension is only an **intent**: why it exists. How it is built comes when its turn comes, on the new core.

## The three we intend

**VPN.** Decide from anywhere without exposing anything. You reach your Debussy from your phone, away from home, through a private
network and an encrypted connection, so the console is never open to the internet and your attention is not tied to one place.

**Schedule.** Work while you are away, ask while you are here. Debussy knows your hours: agents use the time you are not available,
and the questions that need you wait for the hours you have set to review, rather than interrupting the day.

**Usage.** Improve the console by knowing how it is used. Self Analytics: on your own machine, it notes where you click, what you open or
only scroll past, where you write and what you drop (never the text, nor its length), and the time each place costs you. You read the digest,
wipe it in one gesture, and may hand it to an agent through a card, after seeing exactly what leaves. Off by default. Its intent is in
[`usage/`](usage/README.md); ADR 0086.

The earlier code of vpn stays in the branch `v4`, the previous engine, frozen.

## A new extension

Copy [`template/`](template/) (an intent sheet and a code skeleton with its test), fill in the intent first, and write nothing else until the intent is clear. An extension holds code only once its intent is settled.
