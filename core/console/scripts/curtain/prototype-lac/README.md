# PROTOTYPE, throwaway: the lake v2 and the hub (not production code)

Answers "what should the loading screen look like, and how does it become a hub once signed in?". The proposal, with its captures:
https://claude.ai/artifact/XwkwMFHD83KnHCKBWxhKD8 (private to its owner).

- `scenes/v2.mjs`: the scene redrawn in the same vocabulary (ADR 0114: same roles, same modifiers); `scenes/v2.svg.txt` its output.
  Builds with `node build.mjs scenes/v2.mjs scenes/v2.svg.txt`; `node check.mjs scenes/v2.svg.txt` runs `sceneOr` and the core's grammar.
- `hub.mjs`: three hubs drawn over the curtain (A the pause menu, B the inhabited lake, C the shore), illustrative data.
- `render.mjs`, `crop.mjs`, `strip.mjs`, `guide.mjs`: the real curtain (utils/curtain.ts, curtain.css) around any scene, at the windows people have.
  `lib/windows.mjs` computes what each window sees of the 480x432 world.

The tools need Playwright (`/opt/node-tools/node_modules/playwright` in the cloud container) and write under `out/`.
