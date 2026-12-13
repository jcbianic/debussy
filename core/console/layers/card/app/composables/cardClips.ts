// The linked playback of a proof's clips (card 507): one clock, the longest clip's, and one gesture (play, pause, seek) that acts on every clip.
// A shorter clip stops on its last frame (`ended` says at what time) while the other goes on; a clip that drifts more than DRIFT from the one that leads is set right.
const DRIFT = 0.3;

/** `key` changes when the panes show other clips: a pane keeps its `<video>` and only its `src` changes, which loads again and pauses it. */
export function cardClips(elements: () => HTMLVideoElement[], key: () => unknown = () => null) {
  const playing = ref(false);
  const at = ref(0);
  const length = ref(0);
  const ended = ref<(number | null)[]>([]);
  let els: HTMLVideoElement[] = [];
  let off: (() => void)[] = [];

  const lead = () => els.reduce<HTMLVideoElement | undefined>((best, e) => (Number.isFinite(e.duration) && (!best || e.duration > best.duration) ? e : best), undefined);
  const measure = () => {
    length.value = lead()?.duration ?? 0;
    ended.value = els.map((e, i) => ended.value[i] ?? null);
  };
  const play = (e: HTMLVideoElement) => { try { void Promise.resolve(e.play()).catch(() => {}); } catch { /* a refused play is not an error */ } };

  function seek(t: number) {
    at.value = t;
    ended.value = els.map((e) => {
      const to = Number.isFinite(e.duration) ? Math.min(t, e.duration) : t;
      e.currentTime = to;
      const done = Number.isFinite(e.duration) && t >= e.duration && e !== lead();
      if (!done && playing.value && e.paused) play(e);
      return done ? e.duration : null;
    });
  }
  function pause() { for (const e of els) e.pause(); playing.value = false; }
  function toggle() {
    if (playing.value) return pause();
    if (!els.length) return;
    if (at.value >= length.value && length.value > 0) seek(0);
    playing.value = true;
    for (const [i, e] of els.entries()) if (ended.value[i] === null) play(e);
  }

  function attach() {
    for (const [i, e] of els.entries()) {
      const on = (type: string, fn: () => void) => { e.addEventListener(type, fn); off.push(() => e.removeEventListener(type, fn)); };
      on("loadedmetadata", measure);
      on("durationchange", measure);
      on("timeupdate", () => {
        if (e !== lead()) return;
        at.value = e.currentTime;
        for (const o of els) if (o !== e && !o.paused && Math.abs(o.currentTime - e.currentTime) > DRIFT && e.currentTime <= o.duration) o.currentTime = e.currentTime;
      });
      on("ended", () => {
        if (e === lead()) { at.value = e.duration; pause(); }
        else ended.value = ended.value.map((v, j) => (j === i ? e.duration : v));
      });
    }
  }

  let shown: unknown;
  watch(() => [elements(), key()] as const, ([next, now]) => {
    if (now === shown && next.length === els.length && next.every((e, i) => e === els[i])) return;
    shown = now;
    for (const e of els) e.pause();
    for (const f of off) f();
    off = [];
    els = [...next];
    playing.value = false;
    at.value = 0;
    ended.value = els.map(() => null);
    measure();
    attach();
  }, { immediate: true, flush: "sync" });
  onScopeDispose(() => { for (const f of off) f(); });

  return { playing, at, length, ended, toggle, seek };
}
