// Lets `node --test` import a .vue file (`node --import ./test/register.mjs`, in `pnpm test`): the hooks are in vue-hooks.mjs.
import { register } from "node:module";

register("./vue-hooks.mjs", import.meta.url);

// The utils' French default (FRENCH, app/utils/format.ts) reads the shell's catalogue only; a brick's utils speak in its own keys. As the browser
// lends its messages to it (`provideFrench`), the tests do: every layer's catalogue, through the harness's vue-i18n (test/i18n.ts, which does it).
await import("./i18n.ts");
