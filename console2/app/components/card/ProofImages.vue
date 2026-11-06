<script setup lang="ts">
import { useCardProofs } from "~/composables/card-detail/slices";
// L'onglet Écrans sur un vrai cœur : les captures avant/après produites par la commande de l'instance (ADR 0006).
import type { CardDetail, Device, Lang, ProofKeyDisplay, ThemeMode } from "~/data/types";
import { axisAvailable, select, variantAt, type ProofSelection } from "~/utils/cardView";

const props = defineProps<{ detail: CardDetail }>();
const { can, isSending, reviewProof, regenerateProof, proofDrafts, addProofDraft, removeProofDraft, sendProofDrafts } = useCardProofs(props.detail.task);
const toast = useToast();

const proofs = computed(() => props.detail.proofs);
const keys = computed(() => proofs.value?.keys ?? []);
const keyId = ref(keys.value[0]?.id ?? "");
const key = computed<ProofKeyDisplay | undefined>(() => keys.value.find((k) => k.id === keyId.value) ?? keys.value[0]);
const sel = ref<ProofSelection>({ device: "mobile", lang: "fr", theme: "light" });
const mode = ref<"side" | "slider">("side");
const pct = ref(50);
const commenting = ref(false);
const composer = ref<{ x: number; y: number } | null>(null);
const text = ref("");
const free = ref("");
const reviewError = ref("");

// Quand la clé change (ou que le cœur en renvoie une autre), la sélection retombe sur une configuration qui existe.
watch(key, (k, old) => {
  if (!k) return;
  if (!variantAt(k, sel.value)) { const v = k.variants[0]!; sel.value = { device: v.device, lang: v.lang, theme: v.theme }; }
  if (k.id !== old?.id) { commenting.value = false; composer.value = null; reviewError.value = ""; }
}, { immediate: true });
watch(sel, () => { composer.value = null; });
watch(() => key.value?.commit, () => { commenting.value = false; composer.value = null; });

const lbl = { mobile: "Mobile", desktop: "Bureau", fr: "FR", en: "EN", light: "Clair", dark: "Sombre" } as const;
const ico: Record<string, string> = { mobile: "i-lucide-smartphone", desktop: "i-lucide-monitor", light: "i-lucide-sun", dark: "i-lucide-moon" };
const cfgLabel = (c: { device: Device; lang: Lang; theme: ThemeMode }) => `${lbl[c.device]} · ${lbl[c.lang]} · ${lbl[c.theme]}`;
const ratio = (d: Device) => (d === "mobile" ? 390 / 844 : 1280 / 800);

const variant = computed(() => (key.value ? variantAt(key.value, sel.value) : undefined));
const stale = computed(() => key.value?.freshness === "stale");
const unknown = computed(() => key.value?.freshness === "unknown");
const isNew = computed(() => !!variant.value && variant.value.beforeUrl === undefined);
const pick = (axis: keyof ProofSelection, value: string) => { if (key.value) sel.value = select(key.value, sel.value, axis, value); };
const axes = computed(() => (key.value ? ([["device", "Appareil", key.value.devices], ["lang", "Langue", key.value.langs], ["theme", "Thème de l'écran", key.value.themes]] as const) : []));
const alt = (side: "Avant" | "Après", v = variant.value) => (key.value && v ? `${side} : ${key.value.name}, ${cfgLabel(v)}` : side);
// Les captures de l'écran clé, toutes configurations, avant puis après : ← / → les parcourent dans la visionneuse (ProofImage).
const gallery = computed(() => (key.value?.variants ?? []).flatMap((v) => [
  ...(v.beforeUrl ? [{ src: v.beforeUrl, alt: alt("Avant", v) }] : []),
  { src: v.afterUrl, alt: alt("Après", v) },
]));

// Commentaires de cette configuration : ceux du cœur, puis les brouillons locaux. Les repères sont numérotés dans cet ordre.
type Row = { id: string; text: string; cfg: string; x?: number; y?: number; n: number; here: boolean; status: string; tone: "draft" | "sent" | "considered"; draft: boolean };
const rows = computed<Row[]>(() => {
  const k = key.value;
  if (!k) return [];
  const same = (c: { device: Device; lang: Lang; theme: ThemeMode }) => c.device === sel.value.device && c.lang === sel.value.lang && c.theme === sel.value.theme;
  let n = 0;
  const make = (c: { id: string; text: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number }, status: string, tone: Row["tone"], draft: boolean): Row => {
    const here = same(c);
    const pos = c.x !== undefined && c.y !== undefined;
    return { id: c.id, text: c.text, cfg: cfgLabel(c), ...(pos ? { x: c.x, y: c.y } : {}), n: here && pos ? ++n : 0, here, status, tone, draft };
  };
  const sent = k.comments.map((c) => make(c, c.status === "considered" ? (c.consumedIteration === undefined ? "pris en compte" : `pris en compte à l'itération ${c.consumedIteration}`) : "envoyé", c.status, false));
  const drafts = proofDrafts.value.filter((d) => d.key === k.id).map((d) => make(d, "brouillon, pas encore envoyé", "draft", true));
  return [...sent, ...drafts];
});
const pins = computed(() => rows.value.filter((r) => r.n && r.here));
const draftCount = computed(() => proofDrafts.value.length);

const reviewText = computed(() => {
  const r = key.value?.review;
  if (!r) return "";
  const when = r.atMin === undefined ? "" : r.atMin < 1 ? " à l'instant" : ` il y a ${fmtDuration(r.atMin)}`;
  return `${r.state === "ok" ? "Validé" : "À revoir"}${when}`;
});
const sendingReview = computed(() => !!key.value && isSending(`proof-review:${key.value.id}`));
const regenerating = computed(() => isSending("proof-regen"));
const sendingDrafts = ref(false);

function onPin(p: { x: number; y: number }) {
  composer.value = p; text.value = "";
  nextTick(() => document.querySelector<HTMLInputElement>(".pinform input")?.focus());
}
function addDraft(pos?: { x: number; y: number }) {
  const k = key.value;
  const value = pos ? text.value : free.value;
  if (!k || !value.trim()) return;
  addProofDraft({ key: k.id, ...sel.value, ...(pos ? { x: pos.x, y: pos.y } : {}), text: value });
  if (pos) { composer.value = null; text.value = ""; } else free.value = "";
}
async function review(state: "ok" | "retry") {
  const k = key.value;
  if (!k) return;
  reviewError.value = "";
  const r = await reviewProof(k.id, state);
  if (!r.ok) { reviewError.value = r.message; toast.add({ title: "Revue refusée", description: r.message, color: "warning", icon: "i-lucide-triangle-alert" }); return; }
  toast.add({ title: state === "ok" ? "Écran validé" : "Écran à revoir", description: `${k.name} : ${state === "ok" ? "la capture est validée" : "retour demandé à la session"}.`, color: "success", icon: "i-lucide-circle-check" });
}
async function regen() {
  const r = await regenerateProof(key.value?.id);
  toast.add(r.ok ? { title: r.note ? "Régénération demandée" : "Captures régénérées", description: r.note ?? "Les nouvelles captures sont arrivées.", color: r.note ? "info" : "success", icon: "i-lucide-refresh-cw" } : { title: "Régénération impossible", description: r.message, color: "warning", icon: "i-lucide-triangle-alert" });
}
async function sendAll() {
  sendingDrafts.value = true;
  try {
    const { sent, failures } = await sendProofDrafts();
    if (sent) toast.add({ title: `${sent} retour${sent > 1 ? "s" : ""} renvoyé${sent > 1 ? "s" : ""} à la session`, description: "Lu à la prochaine itération de build.", color: "success", icon: "i-lucide-send" });
    if (failures.length) toast.add({ title: `${failures.length} retour${failures.length > 1 ? "s" : ""} non envoyé${failures.length > 1 ? "s" : ""}`, description: `${failures[0]!.message}. Les brouillons restent là.`, color: "error", icon: "i-lucide-triangle-alert" });
  } finally { sendingDrafts.value = false; }
}
function moveKey(d: number, e: KeyboardEvent) {
  e.preventDefault();
  const i = keys.value.findIndex((k) => k.id === key.value?.id);
  keyId.value = keys.value[(i + d + keys.value.length) % keys.value.length]!.id;
  nextTick(() => document.querySelector<HTMLElement>(`[data-shot-key="${keyId.value}"]`)?.focus());
}
const failedThumbs = ref<Set<string>>(new Set());
const ageOf = (min?: number) => (min === undefined ? "" : ` · ${min < 1 ? "à l'instant" : `il y a ${fmtDuration(min)}`}`);
</script>

<template>
  <div class="pane">
    <div v-if="key && variant" class="shots">
      <ul class="keys" role="listbox" aria-label="Écrans clés" aria-orientation="horizontal">
        <li v-for="k in keys" :key="k.id" role="presentation">
          <button type="button" role="option" :aria-selected="k.id === key.id" :tabindex="k.id === key.id ? 0 : -1" :data-shot-key="k.id" :class="{ on: k.id === key.id }" @click="keyId = k.id" @keydown.right="moveKey(1, $event)" @keydown.left="moveKey(-1, $event)">
            <span class="kn">{{ k.name }}</span>
            <span class="ks">
              <span v-if="k.freshness === 'stale'" class="tag warn"><UIcon name="i-lucide-triangle-alert" class="ic" />périmée</span>
              <span v-else-if="k.freshness === 'fresh'" class="tag mute"><UIcon name="i-lucide-check" class="ic" />à jour</span>
              <span v-else class="tag mute"><UIcon name="i-lucide-circle-help" class="ic" />fraîcheur inconnue</span>
              <span v-if="k.review?.state === 'ok'" class="tag ok"><UIcon name="i-lucide-circle-check" class="ic" />validé</span>
              <span v-else-if="k.review?.state === 'retry'" class="tag human"><UIcon name="i-lucide-rotate-ccw" class="ic" />à revoir</span>
              <span v-else class="tag mute">non revu</span>
            </span>
          </button>
        </li>
      </ul>

      <section class="expect" aria-label="Ce qu'il faut vérifier">
        <h3>Ce qu'il faut vérifier</h3>
        <p>{{ key.expected || "L'instance n'a pas précisé ce qu'il faut vérifier sur cet écran." }}</p>
        <p class="meta">Capturé au commit <span class="mono">{{ key.shortCommit }}</span>{{ ageOf(key.capturedMin) }}<template v-if="proofs?.shortHead && !stale"> · la branche est à <span class="mono">{{ proofs.shortHead }}</span></template></p>
      </section>

      <div class="ctrls">
        <div v-for="[axis, label, list] in axes" :key="axis" class="seg" role="group" :aria-label="label">
          <button v-for="o in list" :key="o" type="button" :aria-pressed="sel[axis] === o" :class="{ on: sel[axis] === o }" :disabled="!axisAvailable(key, sel, axis, o)" :title="axisAvailable(key, sel, axis, o) ? undefined : 'Pas de capture pour cette combinaison'" @click="pick(axis, o)">
            <UIcon v-if="ico[o]" :name="ico[o]!" class="ic" />{{ lbl[o as keyof typeof lbl] }}
          </button>
        </div>
        <span class="gap" />
        <div class="seg" role="group" aria-label="Mode de comparaison">
          <button type="button" :aria-pressed="mode === 'side'" :class="{ on: mode === 'side' }" @click="mode = 'side'"><UIcon name="i-lucide-columns-2" class="ic" />Côte à côte</button>
          <button type="button" :aria-pressed="mode === 'slider'" :class="{ on: mode === 'slider' }" :disabled="isNew" :title="isNew ? 'Écran nouveau : rien à comparer' : undefined" @click="mode = 'slider'"><UIcon name="i-lucide-move-horizontal" class="ic" />Curseur</button>
        </div>
      </div>

      <div v-if="stale" class="stale" role="status">
        <UIcon name="i-lucide-triangle-alert" class="ic" />
        <span class="msg">Périmée : capturée au commit <span class="mono">{{ key.shortCommit }}</span>, la branche est à <span class="mono">{{ proofs?.shortHead }}</span>. Régénère les captures avant de valider.</span>
        <UButton v-if="can.proofRegenerate" :label="regenerating ? 'Régénération en cours…' : 'Régénérer les captures'" icon="i-lucide-refresh-cw" size="sm" color="warning" variant="soft" :loading="regenerating" :disabled="regenerating" @click="regen" />
        <span v-else class="soft">La régénération n'est pas disponible sur ce cœur.</span>
      </div>
      <p v-else-if="unknown" class="soft" role="status">Fraîcheur inconnue : le cœur ne connaît pas la tête de la branche, on ne devine pas si la capture est à jour.</p>
      <div v-if="!stale" class="regenrow">
        <UButton v-if="can.proofRegenerate" :label="regenerating ? 'Régénération en cours…' : 'Régénérer les captures'" icon="i-lucide-refresh-cw" size="xs" color="neutral" variant="ghost" :loading="regenerating" :disabled="regenerating" @click="regen" />
        <span v-else class="soft">La régénération n'est pas disponible sur ce cœur.</span>
      </div>

      <div class="stage" :data-stale="stale">
        <p v-if="isNew" class="newtag"><UIcon name="i-lucide-sparkles" class="ic" />Nouvel écran : pas de capture « avant ».</p>
        <div v-if="mode === 'side' || isNew" class="pair" :data-device="sel.device">
          <figure v-if="variant.beforeUrl">
            <CardProofImage :src="variant.beforeUrl" :alt="alt('Avant')" :ratio="ratio(sel.device)" :stale="stale" :gallery="gallery" />
            <figcaption><b>Avant</b></figcaption>
          </figure>
          <figure>
            <CardProofImage :src="variant.afterUrl" :alt="alt('Après')" :ratio="ratio(sel.device)" :stale="stale" :gallery="gallery" :pinning="commenting && !stale" @pin="onPin">
              <button v-for="p in pins" :key="p.id" type="button" class="pin" :style="{ left: `${p.x}%`, top: `${p.y}%` }" :aria-label="`Repère ${p.n} : ${p.text}`" :title="p.text" @click.stop>{{ p.n }}</button>
            </CardProofImage>
            <figcaption><b>Après</b> · <span class="mono">{{ key.shortCommit }}</span></figcaption>
          </figure>
        </div>
        <figure v-else class="one" :data-device="sel.device">
          <div class="slider">
            <CardProofImage :src="variant.beforeUrl!" :alt="alt('Avant')" :ratio="ratio(sel.device)" :stale="stale" :gallery="gallery" />
            <div class="top" :style="{ clipPath: `inset(0 0 0 ${pct}%)` }"><CardProofImage :src="variant.afterUrl" :alt="alt('Après')" :ratio="ratio(sel.device)" :gallery="gallery" :pinning="commenting && !stale" @pin="onPin" /></div>
            <span class="handle" :style="{ left: `${pct}%` }" aria-hidden="true" />
            <button v-for="p in pins" :key="p.id" type="button" class="pin" :style="{ left: `${p.x}%`, top: `${p.y}%` }" :aria-label="`Repère ${p.n} : ${p.text}`" :title="p.text" @click.stop>{{ p.n }}</button>
          </div>
          <label class="range"><span>Avant</span><input v-model.number="pct" type="range" min="0" max="100" step="1" aria-label="Curseur avant / après" /><span>Après</span></label>
        </figure>
      </div>

      <section class="review" aria-label="Revue de l'écran">
        <p v-if="key.review" class="state" role="status">
          <UIcon :name="key.review.state === 'ok' ? 'i-lucide-circle-check' : 'i-lucide-rotate-ccw'" class="ic" />
          {{ reviewText }} pour la capture du commit&nbsp;<span class="mono">{{ key.shortCommit }}</span>.
        </p>
        <div v-if="can.proofReview || can.proofComment" class="rv">
          <UButton v-if="can.proofReview" label="Valider cet écran" icon="i-lucide-check" :variant="key.review?.state === 'ok' ? 'solid' : 'outline'" color="success" :disabled="stale || sendingReview" :loading="sendingReview" :aria-pressed="key.review?.state === 'ok'" @click="review('ok')" />
          <UButton v-if="can.proofReview" label="À revoir" icon="i-lucide-rotate-ccw" :variant="key.review?.state === 'retry' ? 'solid' : 'outline'" color="warning" :disabled="stale || sendingReview" :aria-pressed="key.review?.state === 'retry'" @click="review('retry')" />
          <UButton v-if="can.proofComment" :label="commenting ? 'Fin du commentaire' : 'Commenter'" icon="i-lucide-map-pin" color="neutral" :variant="commenting ? 'solid' : 'outline'" :disabled="stale" :aria-pressed="commenting" @click="commenting = !commenting; composer = null" />
        </div>
        <p v-if="stale" class="why">Validation et commentaires désactivés : la capture ne correspond plus à la branche, régénère-la d'abord.</p>
        <p v-else-if="commenting" class="why">Clique sur l'image « Après » pour poser un repère, ou écris un retour sans position ci-dessous.</p>
        <p v-if="reviewError" class="why bad" role="alert">{{ reviewError }}</p>

        <template v-if="can.proofComment">
          <form v-if="composer" class="pinform" @submit.prevent="addDraft(composer)">
            <UIcon name="i-lucide-map-pin" class="ic" />
            <UInput v-model="text" class="grow" aria-label="Retour sur ce repère" :placeholder="`Retour au point ${composer.x} %, ${composer.y} % (Entrée pour ajouter)`" @keydown.esc.prevent="composer = null" />
            <UButton type="submit" label="Ajouter" size="sm" :disabled="!text.trim()" />
            <UButton label="Annuler" size="sm" color="neutral" variant="ghost" @click="composer = null" />
          </form>
          <form class="pinform" @submit.prevent="addDraft()">
            <UIcon name="i-lucide-message-square" class="ic" />
            <UInput v-model="free" class="grow" aria-label="Commenter cet écran sans position" placeholder="Commenter cet écran, sans position… (Entrée pour ajouter)" :disabled="stale" />
            <UButton type="submit" label="Ajouter" size="sm" color="neutral" variant="outline" :disabled="stale || !free.trim()" />
          </form>
        </template>

        <ul v-if="rows.length" class="clist" aria-label="Retours sur cet écran">
          <li v-for="r in rows" :key="r.id" :data-s="r.tone">
            <span v-if="r.n" class="pn">{{ r.n }}</span><UIcon v-else name="i-lucide-message-square" class="ic" />
            <span class="ct">{{ r.text }}</span>
            <span class="cfg">{{ r.cfg }}{{ r.x !== undefined ? ` · ${r.x} %, ${r.y} %` : "" }}</span>
            <span class="cs">{{ r.status }}</span>
            <UButton v-if="r.draft" icon="i-lucide-trash-2" size="xs" color="neutral" variant="ghost" aria-label="Supprimer le brouillon" @click="removeProofDraft(r.id)" />
          </li>
        </ul>
      </section>

      <div v-if="can.proofComment" class="bar" :data-on="draftCount > 0">
        <UIcon name="i-lucide-messages-square" class="ic" />
        <span class="num"><b>{{ draftCount }}</b> {{ draftCount > 1 ? "retours en brouillon" : "retour en brouillon" }} · lu à la prochaine itération de build</span>
        <UButton label="Renvoyer à la session" icon="i-lucide-send" size="sm" :disabled="draftCount === 0 || sendingDrafts" :loading="sendingDrafts" @click="sendAll" />
      </div>

      <section class="grid" aria-label="Toutes les configurations">
        <h3>Toutes les configurations</h3>
        <ul>
          <li v-for="v in key.variants" :key="`${v.device}${v.lang}${v.theme}`">
            <button type="button" :class="{ on: v.device === sel.device && v.lang === sel.lang && v.theme === sel.theme }" :aria-pressed="v.device === sel.device && v.lang === sel.lang && v.theme === sel.theme" :aria-label="`${cfgLabel(v)}${v.beforeUrl ? '' : ', nouvel écran'}`" @click="sel = { device: v.device, lang: v.lang, theme: v.theme }">
              <span class="th" :data-device="v.device" :style="{ aspectRatio: String(ratio(v.device)) }">
                <img v-if="!failedThumbs.has(v.afterUrl)" :src="v.afterUrl" :alt="`Après : ${key.name}, ${cfgLabel(v)}`" loading="lazy" decoding="async" :width="v.device === 'mobile' ? 80 : 160" :height="v.device === 'mobile' ? 173 : 100" @error="failedThumbs = new Set([...failedThumbs, v.afterUrl])" />
                <UIcon v-else name="i-lucide-image-off" class="ic" />
              </span>
              <span class="cn">{{ cfgLabel(v) }}</span>
            </button>
          </li>
        </ul>
      </section>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-images" class="big" />
      <p class="t">Aucune capture pour cette carte.</p>
      <p class="s">L'instance n'a pas de commande de preuves, ou rien n'a changé à l'écran. Pour en produire, l'instance fournit <span class="mono">DEBUSSY_PROOF_COMMAND</span> (une commande, tableau JSON, lancée après un build vert) : elle écrit les captures avant/après et un manifeste, le moteur les range et les rattache au commit.</p>
    </div>
  </div>
</template>

<style scoped>
.shots { display: flex; flex-direction: column; gap: 16px; }
.ic { width: 14px; height: 14px; flex: none; }
.keys { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 8px; }
.keys button { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; text-align: left; padding: 8px 12px; background: none; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); cursor: pointer; color: var(--sk-ink); }
.keys button:hover { background: var(--sk-sunk); }
.keys button.on { border-color: var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 10%, transparent); }
.keys button:focus-visible, .seg button:focus-visible, .grid button:focus-visible, .range input:focus-visible, .pin:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.kn { font-size: 13.5px; font-weight: 600; }
.ks { display: flex; flex-wrap: wrap; gap: 4px 10px; font-size: 12px; }
.tag { display: inline-flex; align-items: center; gap: 4px; } .tag .ic { width: 12px; height: 12px; }
.tag.mute { color: var(--sk-ink3); } .tag.warn { color: var(--sk-warn); } .tag.ok { color: var(--sk-ok); } .tag.human { color: var(--sk-human); }
.expect { padding: 12px 14px; background: var(--sk-sunk); border-radius: var(--sk-radius); }
.expect h3 { margin: 0 0 4px; font-size: 14px; font-weight: 600; }
.expect p { margin: 0; font-size: 14.5px; line-height: 1.55; max-width: 70ch; }
.expect .meta { margin-top: 6px; font-size: 12px; color: var(--sk-ink3); }
.ctrls { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; } .gap { flex: 1; }
.seg { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; }
.seg button { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; background: none; border: 0; border-right: 1px solid var(--sk-line); font-size: 12.5px; color: var(--sk-ink2); cursor: pointer; }
.seg button:last-child { border-right: 0; }
.seg button:hover:not(:disabled) { background: var(--sk-sunk); color: var(--sk-ink); }
.seg button.on { background: color-mix(in oklab, var(--sk-accent) 16%, transparent); color: var(--sk-ink); font-weight: 600; }
.seg button:disabled { opacity: .4; cursor: not-allowed; text-decoration: line-through; }
.stale { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 12px; border: 1px solid color-mix(in oklab, var(--sk-warn) 50%, var(--sk-line)); background: color-mix(in oklab, var(--sk-warn) 10%, transparent); border-radius: var(--sk-radius); font-size: 13px; }
.stale > .msg { flex: 1; min-width: 220px; } .stale > .ic { color: var(--sk-warn); }
.soft { font-size: 12px; color: var(--sk-ink3); margin: 0; }
.regenrow { display: flex; align-items: center; gap: 8px; margin: -6px 0 0; }
.stage { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 20px 12px; background: var(--sk-sunk); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.newtag { margin: 0; display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--sk-info); }
.pair { display: flex; flex-wrap: wrap; gap: 28px; justify-content: center; width: 100%; }
figure { margin: 0; display: flex; flex-direction: column; align-items: center; gap: 8px; max-width: 100%; }
.pair[data-device="mobile"] figure { width: 240px; } .pair[data-device="desktop"] figure { width: min(100%, 520px); }
figcaption { font-size: 12.5px; color: var(--sk-ink2); }
.one { width: 100%; } .one[data-device="mobile"] { width: 280px; } .one[data-device="desktop"] { width: min(100%, 720px); }
.slider { position: relative; width: 100%; } .top { position: absolute; inset: 0; }
.handle { position: absolute; top: 0; bottom: 0; width: 2px; margin-left: -1px; background: var(--sk-accent); pointer-events: none; }
.pin { position: absolute; width: 22px; height: 22px; margin: -11px 0 0 -11px; border-radius: 50%; display: grid; place-items: center; background: var(--sk-accent); color: var(--sk-on-accent); border: 2px solid #fff; font-size: 11px; font-weight: 700; cursor: default; z-index: 2; box-shadow: 0 1px 4px rgb(0 0 0 / .35); }
.range { display: flex; align-items: center; gap: 10px; font-size: 12.5px; color: var(--sk-ink2); width: min(100%, 320px); }
.range input { flex: 1; accent-color: var(--sk-accent); }
.review { display: flex; flex-direction: column; gap: 10px; }
.state { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); }
.rv { display: flex; flex-wrap: wrap; gap: 8px; }
.why { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .why.bad { color: var(--sk-bad, var(--sk-warn)); }
.pinform { display: flex; align-items: center; gap: 8px; max-width: 640px; } .grow { flex: 1; min-width: 0; }
.clist { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; max-width: 760px; }
.clist li { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 4px 8px; font-size: 13px; line-height: 1.45; }
.clist .ct { flex: 1; min-width: 160px; overflow-wrap: anywhere; } .cs, .cfg { font-size: 11.5px; color: var(--sk-ink3); }
.clist li[data-s="draft"] .cs { color: var(--sk-warn); } .clist li[data-s="sent"] .cs, .clist li[data-s="considered"] .cs { color: var(--sk-ok); }
.pn { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; background: var(--sk-accent); color: var(--sk-on-accent); font-size: 11px; font-weight: 700; flex: none; }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink2); }
.bar .num { margin-right: auto; } .bar[data-on="true"] { border-color: var(--sk-accent); color: var(--sk-ink); }
.grid { display: flex; flex-direction: column; gap: 10px; padding-top: 18px; border-top: 1px solid var(--sk-line); }
.grid h3 { margin: 0; font-size: 14px; font-weight: 600; }
.grid ul { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 12px; }
.grid button { display: flex; flex-direction: column; gap: 5px; align-items: flex-start; padding: 6px; background: none; border: 1px solid transparent; border-radius: var(--sk-radius); cursor: pointer; font-size: 12px; color: var(--sk-ink2); }
.grid button:hover { background: var(--sk-sunk); }
.grid button.on { border-color: var(--sk-accent); color: var(--sk-ink); background: color-mix(in oklab, var(--sk-accent) 8%, transparent); }
.th { display: grid; place-items: center; overflow: hidden; border: 1px solid var(--sk-line); border-radius: 6px; background: var(--sk-surface); }
.th[data-device="mobile"] { width: 80px; } .th[data-device="desktop"] { width: 160px; }
.th img { display: block; width: 100%; height: 100%; object-fit: contain; }
.empty { display: flex; flex-direction: column; gap: 8px; padding: 36px 4px; max-width: 64ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; line-height: 1.55; }
</style>
