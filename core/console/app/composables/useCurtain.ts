// The kept curtain (ADR 0104, amendment of card 317): the instance's scene, its name, the Debussy that runs it and the reader's language,
// kept by the browser (`localStorage`) to be drawn when the server does not answer. The layout feeds it on each load (`fresh`); the door
// and the invitation read it without feeding it. Nothing is read before the mount: the server draws the lake, the browser the kept scene.
// What is kept is checked again by `sceneOr` before it is drawn (a cache must never become a persistent XSS): a scene that no longer passes
// is the lake (`scene: null`).
import { sceneOr, KEPT_KEY } from "../utils/curtain";

/** What the browser keeps: `scene` null is the lake. */
export interface Kept { v: 1; scene: string | null; name: string | null; version: string | null; language: string }
/** What the layout knows now; `scene` undefined: not read (the server did not answer), the kept one stays; null: the lake (none, or refused). */
export interface FreshCurtain { scene?: string | null; name?: string | null; version?: string | null; language: string }

function read(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEPT_KEY) ?? "null");
    if (!k || k.v !== 1) return null;
    const text = (v: unknown) => (typeof v === "string" ? v : null);
    return { v: 1, scene: sceneOr(k.scene), name: text(k.name), version: text(k.version), language: text(k.language) ?? "fr" };
  } catch { return null; }
}

export function useCurtain(fresh?: MaybeRefOrGetter<FreshCurtain | undefined>) {
  const kept = useState<Kept | null>("curtain-kept", () => null);
  onMounted(() => {
    kept.value = read();
    watch(() => toValue(fresh), (now) => {
      if (!now) return;
      const before = kept.value;
      const next: Kept = {
        v: 1,
        scene: now.scene === undefined ? (before?.scene ?? null) : sceneOr(now.scene),
        name: now.name === undefined ? (before?.name ?? null) : now.name,
        version: now.version ?? before?.version ?? null,
        language: now.language,
      };
      kept.value = next;
      try { localStorage.setItem(KEPT_KEY, JSON.stringify(next)); } catch { /* private browsing, quota: the lake next time */ }
    }, { immediate: true, deep: true });
  });
  return readonly(kept);
}
