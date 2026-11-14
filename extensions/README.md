# Extensions

An extension is something Debussy can do for you that you may not want: optional, added or removed without touching the core. Here
an extension is only an **intent**: why it exists. How it is built comes when its turn comes, on the new core.

## The three we intend

**Voice.** Answer from anywhere without a screen. You dictate a message to a session and hear its answer read aloud, so a question
that needs you can be settled while you walk, cook or drive, instead of waiting for you at a desk.

**VPN.** Decide from anywhere without exposing anything. You reach your Debussy from your phone, away from home, through a private
network and an encrypted connection, so the console is never open to the internet and your attention is not tied to one place.

**Schedule.** Work while you are away, ask while you are here. Debussy knows your hours: agents use the time you are not available,
and the questions that need you wait for the hours you have set to review, rather than interrupting the day.

The earlier code of voice and vpn stays in the branch `legacy`, the previous engine, frozen.

## A new extension

Copy [`template/`](template/) (an intent sheet and a code skeleton with its test), fill in the intent first, and write nothing else until the intent is clear. An extension holds code only once its intent is settled: [`voice/`](voice/) is the first (ADR 0058).
