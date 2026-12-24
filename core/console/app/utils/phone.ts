import { encode } from "uqr";

/** The address a phone of the same network opens the console at: the one this page was asked at, or null on loopback, which leads a phone to itself. */
export function phoneAddress(url: URL): string | null {
  return /^(localhost|127(\.\d+){3}|\[::1\])$/.test(url.hostname) ? null : url.origin;
}

/** A text as a QR code: the side of its square, its quiet zone of 4 modules within, and the path of its dark modules, a run of a row each. */
export function qrPath(text: string): { side: number; d: string } {
  const { data } = encode(text, { border: 4 });
  const runs = data.flatMap((row, y) => [...row.map((dark) => (dark ? "1" : "0")).join("").matchAll(/1+/g)].map((run) => `M${run.index} ${y}h${run[0].length}v1h-${run[0].length}z`));
  return { side: data.length, d: runs.join("") };
}
