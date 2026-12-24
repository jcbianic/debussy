// What a page says of its crumbs while the server draws it. The header is set up before the page, which alone knows the name of what its address says by an id: so its crumbs are drawn once the page is there.
import { soon } from "./soon.ts";

/** How long the header waits for a page that never says it is there, for it draws itself in no frame. No other is waited for in vain: the server answers once the whole page is drawn, its header with it. */
const FRAME_MS = 1000;

/** Of one page drawn: what it says is told as the header is drawn, once the page is there, or failed: what comes later is told to no one, and the payload never says a crumb the header did not draw. */
export function pageNaming() {
  const said: (() => void)[] = [];
  let there = () => {};
  const page = new Promise<void>((come) => { there = come; });
  return {
    say: (tell: () => void) => { said.push(tell); },
    there: () => { there(); },
    drawn: async () => { await soon(page, true, FRAME_MS); for (const tell of said) tell(); },
  };
}
