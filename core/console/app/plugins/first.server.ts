// What a page needs of the gateway, asked as soon as the server knows which page it draws: who asks (the language and the door wait for it), what the layout draws on every page, then what
// the page declares it reads (its meta's `reads`). The gateway answers one read at a time; it does while the console readies the rest, rather than after. Whoever has no badge is refused each
// but the first, which nobody reads: they are led to the door (middleware/director.global.ts). `parallel`: the plugins that follow do not wait for the answer, but the one that says so.
import type { Schemas } from "~/utils/gateway.gen";
import { atTheDoor } from "~/utils/locale";

export default defineNuxtPlugin({
  name: "debussy:first",
  enforce: "pre",
  parallel: true,
  dependsOn: ["nuxt:router"],
  async setup() {
    const known = useState<Schemas["Director"] | null>("director", () => null);
    useState(RENDER_PAST, readPast);
    const asked = useServerFetch()<Schemas["Director"]>("/api/director").catch(() => null);
    const page = useRouter().currentRoute.value;
    if (!atTheDoor(page.path)) readAhead([instanceReads().about(), speakerRead(), boardReads().list(), ...(page.meta.reads?.(page) ?? [])]);
    known.value = await asked;
  },
});
