// What the console compresses as it answers a browser that is not at the hub (ADR 0107 D7): its pages, its catalogues and the relay of
// /api, which no build can compress ahead. The assets are not its business: the build wrote them compressed (`compressPublicAssets`), and
// what is already encoded is left as it is. At the hub nothing is compressed: the loopback gains nothing, and the CPU would be spent for
// it. `server/middleware/zip.ts` asks `atHub` (server/utils/hub.ts) and calls `compressAnswer`.
import type { ServerResponse } from "node:http";
import { constants, createBrotliCompress, createGzip } from "node:zlib";

export type Encoding = "br" | "gzip";

/** The encoding to answer in, from the request's `Accept-Encoding`: brotli before gzip, neither when refused (`q=0`) or not offered. */
export function encodingOf(accept: string | undefined): Encoding | undefined {
  const offered = new Set((accept ?? "").toLowerCase().split(",").flatMap((part) => {
    const [name, ...params] = part.split(";").map((p) => p.trim());
    return params.some((p) => /^q=0(\.0*)?$/.test(p)) || !name ? [] : [name];
  }));
  return offered.has("br") ? "br" : offered.has("gzip") ? "gzip" : undefined;
}

// Text: what compresses 8 to 30 times. The event stream (`text/event-stream`, /api/changes) is not, so that each event leaves when it is said.
const TEXT = /^(text\/(html|plain|css|javascript)|application\/(json|javascript)|image\/svg\+xml)\b/i;
const SMALL = 1024;   // below, the encoding's frame costs what it saves

/** Whether an answer is worth compressing: a body of text of a size that pays (unknown while it streams), not already encoded. */
export function worthCompressing(answer: { status: number; type?: string; encoding?: string; length?: number }): boolean {
  if (answer.status === 204 || answer.status === 304 || answer.encoding) return false;
  return TEXT.test(answer.type ?? "") && (answer.length === undefined || answer.length >= SMALL);
}

const sizeOf = (chunk: unknown): number => (typeof chunk === "string" ? Buffer.byteLength(chunk) : chunk instanceof Uint8Array ? chunk.length : 0);

/** From now on, `res` sends its body compressed in `encoding` when it is worth it, decided at its first byte, by its headers then. */
export function compressAnswer(res: ServerResponse, encoding: Encoding): void {
  const write = res.write.bind(res) as (...args: unknown[]) => boolean;
  const end = res.end.bind(res) as (...args: unknown[]) => ServerResponse;
  let zip: ReturnType<typeof createGzip> | undefined;
  let decided = false;
  // `size`: the body's, when `end` sends it whole; a first `write` says nothing of the size of what follows (the header may).
  const decide = (size?: number) => {
    if (decided) return;
    decided = true;
    const header = (name: string) => res.getHeader(name)?.toString();
    const length = header("content-length");
    if (res.headersSent || !worthCompressing({ status: res.statusCode, type: header("content-type"), encoding: header("content-encoding"), length: length === undefined ? size : Number(length) })) return;
    zip = encoding === "br" ? createBrotliCompress({ params: { [constants.BROTLI_PARAM_QUALITY]: 4 } }) : createGzip({ level: 6 });
    res.setHeader("content-encoding", encoding);
    res.removeHeader("content-length");
    res.appendHeader("vary", "Accept-Encoding");
    // The answer keeps the contract of a stream: its `write` says when to wait, and its `drain` when to go on, which the socket alone would
    // never say (it is written only by `zip`). While the socket is full, `zip` waits, so that a browser that reads slowly holds the source.
    const coded = zip;
    coded.on("data", (chunk: Buffer) => { if (!write(chunk)) coded.pause(); });
    coded.on("drain", () => res.emit("drain"));
    res.on("drain", () => { if (!res.writableNeedDrain) coded.resume(); });
    coded.on("end", () => end());
    coded.on("error", (e) => res.destroy(e));
    res.on("close", () => { if (!res.writableFinished) coded.destroy(); });   // the browser went away: what is left is not compressed
  };
  res.write = ((chunk: unknown, ...rest: unknown[]) => {
    decide();
    return zip ? (zip.write as (...args: unknown[]) => boolean)(chunk, ...rest) : write(chunk, ...rest);
  }) as typeof res.write;
  // end(), end(done), end(chunk), end(chunk, done), end(chunk, encoding), end(chunk, encoding, done): Node's forms of it.
  res.end = ((...args: unknown[]) => {
    const done = typeof args.at(-1) === "function" ? args.pop() as () => void : undefined;
    const [chunk, chunkEncoding] = args;
    decide(sizeOf(chunk));
    if (!zip) return end(...args, ...(done ? [done] : []));
    if (done) res.once("finish", done);
    if (chunk === undefined || chunk === null) zip.end();
    else (zip.end as (...a: unknown[]) => void)(chunk, ...(chunkEncoding === undefined ? [] : [chunkEncoding]));
    return res;
  }) as typeof res.end;
}
