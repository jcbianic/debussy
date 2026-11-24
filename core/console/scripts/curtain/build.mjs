// Writes the curtain's drawing where the console reads it: `node scripts/curtain/build.mjs`. scene.test.mjs holds the file to this output.
import { writeFileSync } from "node:fs";
import { curtainScene } from "./scene.mjs";

export const OUT = new URL("../../app/assets/brand/clair-de-lune.svg.txt", import.meta.url);

if (import.meta.url === `file://${process.argv[1]}`) {
  const svg = curtainScene();
  writeFileSync(OUT, svg);
  console.log(`${OUT.pathname}: ${Buffer.byteLength(svg)} bytes`);
}
