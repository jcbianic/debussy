// What is made of a file, kept on disk from one run to the next: the components vue-hooks.mjs compiles. An entry serves as long as all it was made of is
// as it was: the `tools`, what it is made `from`, and the files read by then (`deps`), for it or for another: Vue's compiler reads a file of types once,
// and does not name each one it takes from its memory.
import { hash } from "node:crypto";
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const digest = (value) => hash("sha1", JSON.stringify(value));

export function keeper(dir, tools) {
  const made = digest(tools), marks = new Map();
  /* A file is known by the text it was read with, the one an entry is made of, were it written again meanwhile. */
  const read = (file) => { const text = readFileSync(file, "utf8"); marks.set(file, digest(text)); return text; };
  const mark = (file) => { if (!marks.has(file)) read(file); return marks.get(file); };
  /** The text `make()` gives for `name`, its files read through `read`: made again only once something it was made of has changed. */
  function keep(name, from, make) {
    const at = resolve(dir, digest(name)), known = digest([made, from]);
    try {
      const entry = JSON.parse(readFileSync(at, "utf8"));
      if (entry.known === known && entry.deps.every(([file, was]) => mark(file) === was)) return entry.text;
    } catch { /* none yet, or a file it was made of is gone */ }
    const text = make();
    mkdirSync(dir, { recursive: true });
    writeFileSync(`${at}.${process.pid}`, JSON.stringify({ known, deps: [...marks], text }));
    renameSync(`${at}.${process.pid}`, at);   // whole or not at all: the processes of a run write and read the same entries
    return text;
  }
  return { read, keep };
}
