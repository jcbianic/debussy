// The shards of an e2e file: its tests run in several processes at once, each on an instance of its own, each taking whole chapters.
// A chapter is a run of tests that needs nothing the tests before it left: `chapter("name")` opens one, where it stands in the file. The
// chapters go to the shards by their number of tests, the largest first to the least loaded shard, and each shard runs its own in the
// file's order. A chapter opened with `{ every: true }` runs in every shard, after the shard's own: what closes a run (its last checks, the
// stop). One opened with `{ alone: true }` needs the machine to itself (the queue holds its line on a loaded machine): it runs in the shard
// `alone`, once the others are done. The tests before the first chapter are a chapter of their own. Which shard a process is: E2E_SHARD,
// `i/n` or `alone`; none, the whole file.

const OPENS = /^chapter\("([^"]+)"(?:, \{ (every|alone): true \})?\);/;
const TEST = /^\s*test\(/;

/** The shard a process is, `{ index, count }` (1-based), from E2E_SHARD's `i/n`; none: the one shard of the whole file; `alone`: index -1. */
export function shardOf(value) {
  if (!value) return { index: 1, count: 1 };
  if (value === "alone") return { index: -1, count: 1 };
  const m = /^(\d+)\/(\d+)$/.exec(value);
  const [index, count] = m ? [Number(m[1]), Number(m[2])] : [0, 0];
  if (!(count >= 1 && index >= 1 && index <= count)) throw new Error(`E2E_SHARD must be i/n with 1 ≤ i ≤ n, or alone, not ${JSON.stringify(value)}`);
  return { index, count };
}

/** The chapters of a file's source, in order: `{ name, every, alone, tests }`, the tests it declares counted by their line (a test in a loop once). */
export function chapters(source) {
  const found = [{ name: "", every: false, alone: false, tests: 0 }];
  for (const line of source.split("\n")) {
    const opened = OPENS.exec(line);
    if (opened) {
      if (found.some((c) => c.name === opened[1])) throw new Error(`the chapter ${JSON.stringify(opened[1])} is opened twice`);
      found.push({ name: opened[1], every: opened[2] === "every", alone: opened[2] === "alone", tests: 0 });
    } else if (TEST.test(line)) found.at(-1).tests += 1;
  }
  return found.filter((c) => c.name !== "" || c.tests > 0);
}

/** Which shard runs each chapter, by name: 1 to `count`, 0 for a chapter of every shard, -1 for one of the shard `alone`. The largest go
 *  first, each to the shard with the fewest tests so far (the first of them on a tie): the same file and count give the same shards, on any machine. */
export function assign(found, count) {
  const load = Array(count).fill(0);
  const shard = new Map(found.filter((c) => c.every || c.alone).map((c) => [c.name, c.every ? 0 : -1]));
  for (const c of found.filter((c) => !c.every && !c.alone).sort((a, b) => b.tests - a.tests)) {
    const least = load.indexOf(Math.min(...load));
    shard.set(c.name, least + 1);
    load[least] += c.tests;
  }
  return shard;
}

/** `test` and `chapter` for a file whose source is `source`, run as the shard E2E_SHARD says: a test of a chapter of another shard is not
 *  declared at all; the whole file (no E2E_SHARD) declares every test. `chapter(name)` must stand on a line of its own as `OPENS` reads it,
 *  else it throws. */
export function sharded(test, source, value = process.env.E2E_SHARD) {
  const { index, count } = shardOf(value);
  const shard = assign(chapters(source), count);
  const ours = (name) => !value || !shard.has(name) || shard.get(name) === 0 || shard.get(name) === index;
  let mine = ours("");
  const chapter = (name) => {
    if (!shard.has(name)) throw new Error(`the chapter ${JSON.stringify(name)} is not read from the source: open it on a line of its own`);
    mine = ours(name);
  };
  return { test: (...args) => (mine ? test(...args) : undefined), chapter };
}
