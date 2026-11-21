// Lets `node --test` import a .vue file (`node --import ./test/register.mjs`, in `pnpm test`): the hooks are in vue-hooks.mjs.
import { register } from "node:module";

register("./vue-hooks.mjs", import.meta.url);

// The harness's vue-i18n (test/i18n.ts) carries every layer's catalogue: `mount` and `tongueOf` read it.
await import("./i18n.ts");
