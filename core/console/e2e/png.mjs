import zlib from "node:zlib";

/** A PNG of one colour `[r, g, b]`, `w` by `h`, with a white stripe across its middle: a fixture image that is valid and tells itself apart. */
export function solid(w, h, [r, g, b]) {
  const rows = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const stripe = y > h / 2 - 8 && y < h / 2 + 8, o = y * (w * 3 + 1) + 1 + x * 3;
    rows.set(stripe ? [255, 255, 255] : [r, g, b], o);
  }
  const chunk = (type, data) => {
    const head = Buffer.alloc(8), t = Buffer.from(type);
    head.writeUInt32BE(data.length); t.copy(head, 4);
    const crc = Buffer.alloc(4); crc.writeUInt32BE(zlib.crc32(Buffer.concat([t, data])));
    return Buffer.concat([head, data, crc]);
  };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w); ihdr.writeUInt32BE(h, 4); ihdr.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(rows)), chunk("IEND", Buffer.alloc(0))]);
}
