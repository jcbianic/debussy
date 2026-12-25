// `/` is drawn by this server or by the browser (`server/utils/warm.ts`). The first request finds the server cold (`debussy start` asks it, to know
// that the console answers): it is given the curtain, and once answered the server warms up. A call of the console to itself (that warm-up) has no peer on a socket: the page is drawn.
import { drawsHome, warmUp } from "../utils/warm.ts";

export default defineEventHandler(async (event) => {
  if (event.path.split("?")[0] !== "/" || !event.node.req.socket?.remoteAddress) return;
  if (await drawsHome(useRuntimeConfig().coreUrl)) return;
  event.context.nuxt = { ...event.context.nuxt, noSSR: true };
  event.node.res.once("finish", () => void warmUp(() => useNitroApp().localFetch("/")));
});
