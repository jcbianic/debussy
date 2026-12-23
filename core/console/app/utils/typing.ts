/** What a field asks for as it is typed in: at once while nothing it asked is under way, else once more, for what is typed by then, when that has
 *  answered, or `WAIT` after the key if it is slow to (`signal` then aborts it). The first key waits for nothing, and a word typed fast asks for
 *  itself, not for each of its letters. `ask` reads what is typed; `stop` forgets what is under way and what is owed. */
const WAIT = 150;

export function asTyped(ask: (signal: AbortSignal) => Promise<unknown>) {
  let under: AbortController | undefined;
  let owed: ReturnType<typeof setTimeout> | undefined;
  const stop = () => { clearTimeout(owed); owed = undefined; under?.abort(); under = undefined; };
  const now = async () => {
    stop();
    const mine = under = new AbortController();
    try { await ask(mine.signal); } finally {
      if (under === mine) { under = undefined; if (owed !== undefined) void now(); }
    }
  };
  const typed = () => {
    if (!under) return void now();
    clearTimeout(owed);
    owed = setTimeout(() => void now(), WAIT);
  };
  return { typed, stop };
}
