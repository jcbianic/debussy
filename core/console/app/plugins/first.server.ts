// What a page needs of the gateway, asked as soon as the server knows which page it draws: who asks (the language and the door wait for it), what the layout is drawn from, what the page
// declares it reads (its meta's `reads`), then what stands `around` it. The gateway answers one read at a time; it does while the console readies the rest, rather than after. Whoever has no
// badge is refused each but the first, which nobody reads: they are led to the door (middleware/director.global.ts). `parallel`: the plugins that follow do not wait for the answer, but the
// one that says so.
import type { ConsoleRead } from "~/composables/useRead";
import type { Schemas } from "~/utils/gateway.gen";
import { atTheDoor } from "~/utils/locale";

/** What the layout draws around every page: the sidebar's counts, the header's tools, the keys. None holds a page for more than a moment (`soon`): the browser reads what came too late. */
function around(): ConsoleRead[] {
  const session = sessionReads(), account = accountReads(), instance = instanceReads();
  const reads: ConsoleRead[] = [
    boardReads().counts(), planReads().counts(), instance.conversationCounts(),
    session.capacity(), session.ceilings(), hostReads().now(), account.providers(), account.quota(), account.quota("vibe"), instance.upkeep(), instance.draft(), instance.repository(), instance.update(),
    instance.shortcuts(),
  ];
  return reads.map((read) => ({ ...read, fetch: () => soon(read.fetch()) }));
}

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
    if (!atTheDoor(page.path)) readAhead([instanceReads().about(), speakerRead(), boardReads().list(), ...(page.meta.reads?.(page) ?? []), ...around()]);
    known.value = await asked;
  },
});
