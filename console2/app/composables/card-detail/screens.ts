// Les écrans simulés de la démo : régénérer une capture la met au commit courant, la revue (ok / à refaire) ne vaut que pour une capture à jour.
// Un cœur n'a pas ce module : ses captures sont celles de la commande de preuves (proofs.ts).
import type { CardDetail } from "~/data/types";
import { regenerateShot, reviewShot, withShots, type ShotReviews, type Shots } from "~/utils/cardDemo";
import type { CardCtx } from "./context";

export function useScreens(ctx: CardCtx) {
  const { id } = ctx;
  const shotsState = useState<Record<string, Shots>>("card-shots", () => ({}));
  const reviewState = useState<Record<string, ShotReviews>>("card-shot-review", () => ({}));
  const shots = computed(() => shotsState.value[id.value]);
  // Les captures déjà régénérées : ce que lit la revue.
  const visual = computed(() => withShots(ctx.baseDetail.value.visual, shots.value));
  const shotReview = computed<Record<string, "ok" | "retry" | undefined>>(() => reviewState.value[id.value] ?? {});

  function regenShots(keyId: string) {
    const r = regenerateShot(ctx.baseDetail.value.visual, shots.value ?? {}, shotReview.value as ShotReviews, keyId);
    if (!r) return;
    shotsState.value = { ...shotsState.value, [id.value]: r.shots };
    reviewState.value = { ...reviewState.value, [id.value]: r.reviews };
  }
  function setShotReview(keyId: string, v: "ok" | "retry" | undefined): boolean {
    const next = reviewShot(visual.value, shotReview.value as ShotReviews, keyId, v);
    if (!next) return false;
    reviewState.value = { ...reviewState.value, [id.value]: next };
    return true;
  }
  const patch = (d: CardDetail): CardDetail => {
    const v = withShots(d.visual, shots.value);
    return v && v !== d.visual ? { ...d, visual: v } : d;
  };
  return { shotReview, regenShots, setShotReview, patch };
}
