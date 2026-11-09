// Lets `node --test` import a .vue file (`node --import ./test/register.mjs`, in `pnpm test`): the hooks are in vue-hooks.mjs.
import { register } from "node:module";

register("./vue-hooks.mjs", import.meta.url);
