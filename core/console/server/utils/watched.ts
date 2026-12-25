// A read of the browser's, relayed to the gateway (`server/api/[...path].ts`), stops with who asked it: h3 goes on reading the gateway's answer after the browser has left, and the
// stream of changes (ADR 0087) never ends, so that each tab hidden, closed or loaded anew would leave one open between the console and the gateway.
import type { ServerResponse } from "node:http";

/** What `read` answers, `signal` aborted once `res` is closed: read to its end, or left. Left, it answers nothing. Cut at the gateway once its answer had
 *  begun, `res` is cut too: h3 would end it no more than it can say the failure, and the tab would wait for ever on the changes of a gateway that is gone. */
export async function whileWatched<T>(res: ServerResponse, read: (signal: AbortSignal) => Promise<T>): Promise<T | undefined> {
  const gone = new AbortController();
  res.once("close", () => gone.abort());
  try {
    return await read(gone.signal);
  } catch (e) {
    if (gone.signal.aborted) return;
    if (!res.headersSent) throw e;
    res.destroy();
  }
}
