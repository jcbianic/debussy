<script setup lang="ts">
import { useCardScreens } from "~/composables/card-detail/slices";
import type { CardDetail, Device, Lang, ShotKey, ThemeMode } from "~/data/types";

const props = defineProps<{ detail: CardDetail }>();
const { mode: cardMode, regenShots, shotReview, setShotReview, artComments, addArtComment, removeArtComment, sendArtComments, artDraftCount } = useCardScreens(props.detail.task);
const toast = useToast();

const visual = computed(() => props.detail.visual);
const keys = computed(() => visual.value?.keys ?? []);
const keyId = ref(keys.value[0]?.id ?? "");
const key = computed<ShotKey | undefined>(() => keys.value.find((k) => k.id === keyId.value) ?? keys.value[0]);
const stale = (k: ShotKey) => !!visual.value && k.commit !== visual.value.head;
const isStale = computed(() => !!key.value && stale(key.value));
const review = (k: ShotKey) => shotReview.value[k.id];

const commenting = ref(false);
const composer = ref<{ x: number; y: number } | null>(null);
const device = ref<Device>("mobile");
const lang = ref<Lang>("fr");
const theme = ref<ThemeMode>("light");
const mode = ref<"side" | "slider">("side");
const pct = ref(50);
watch(key, (k) => {
  if (!k) return;
  if (!k.devices.includes(device.value)) device.value = k.devices[0]!;
  if (!k.langs.includes(lang.value)) lang.value = k.langs[0]!;
  if (!k.themes.includes(theme.value)) theme.value = k.themes[0]!;
  commenting.value = false; composer.value = null;
}, { immediate: true });

const lbl = { mobile: "Mobile", desktop: "Bureau", fr: "FR", en: "EN", light: "Clair", dark: "Sombre" } as const;
const ico = { mobile: "i-lucide-smartphone", desktop: "i-lucide-monitor", light: "i-lucide-sun", dark: "i-lucide-moon" } as Record<string, string>;

const combos = computed(() => {
  const k = key.value; if (!k) return [];
  return k.devices.flatMap((d) => k.langs.flatMap((l) => k.themes.map((t) => ({ d, l, t }))));
});
const isCur = (c: { d: Device; l: Lang; t: ThemeMode }) => c.d === device.value && c.l === lang.value && c.t === theme.value;
const pick = (c: { d: Device; l: Lang; t: ThemeMode }) => { device.value = c.d; lang.value = c.l; theme.value = c.t; };

// Commentaires ancrés : target = "<clé>|<appareil>|<langue>|<thème>[|x,y]"
const prefix = computed(() => `${key.value?.id}|${device.value}|${lang.value}|${theme.value}`);
const mine = computed(() => artComments.value.filter((c) => c.scope === "screen" && c.target.startsWith(`${key.value?.id}|`)));
const parse = (t: string) => { const [, d, l, th, pos] = t.split("|"); const [x, y] = (pos ?? "").split(",").map(Number); return { cfg: `${lbl[d as Device]} · ${lbl[l as Lang]} · ${lbl[th as ThemeMode]}`, here: t.startsWith(`${prefix.value}`) && (t === prefix.value || t.startsWith(`${prefix.value}|`)), x, y, pos: !!pos }; };
const listed = computed(() => {
  let n = 0;
  return mine.value.map((c) => { const p = parse(c.target); return { c, ...p, n: p.here && p.pos ? ++n : 0 }; });
});
const pins = computed(() => listed.value.filter((r) => r.n).map((r) => ({ x: r.x!, y: r.y!, n: r.n })));

const text = ref("");
const free = ref("");
function onPin(p: { x: number; y: number }) { composer.value = p; text.value = ""; nextTick(() => document.querySelector<HTMLInputElement>(".pinform input")?.focus()); }
function submitPin() {
  if (!composer.value || !text.value.trim()) return;
  addArtComment("screen", `${prefix.value}|${composer.value.x},${composer.value.y}`, text.value.trim());
  composer.value = null; text.value = "";
}
function submitFree() { if (!free.value.trim()) return; addArtComment("screen", prefix.value, free.value.trim()); free.value = ""; }
watch([device, lang, theme], () => { composer.value = null; });

function regen() {
  if (!key.value) return;
  regenShots(key.value.id);
  toast.add({ title: "Captures régénérées", description: `${key.value.name} est à jour avec la branche.`, color: "success", icon: "i-lucide-refresh-cw" });
}
function setRev(v: "ok" | "retry") {
  if (!key.value) return;
  const cur = review(key.value);
  const ok = setShotReview(key.value.id, cur === v ? undefined : v);
  if (ok === false) toast.add({ title: "Capture périmée", description: "Régénère les captures avant de valider.", color: "warning", icon: "i-lucide-triangle-alert" });
}
function sendAll() {
  const n = artDraftCount.value;
  sendArtComments();
  toast.add({ title: `${n} retour${n > 1 ? "s" : ""} renvoyé${n > 1 ? "s" : ""} à la session`, color: "success", icon: "i-lucide-send" });
}
function moveKey(d: number, e: KeyboardEvent) {
  e.preventDefault();
  const i = keys.value.findIndex((k) => k.id === key.value?.id);
  keyId.value = keys.value[(i + d + keys.value.length) % keys.value.length]!.id;
  nextTick(() => document.querySelector<HTMLElement>(`[data-shot-key="${keyId.value}"]`)?.focus());
}
</script>

<template>
  <!-- Vrai cœur : de vraies images ; démo mock : fils de fer simulés. -->
  <CardProofImages v-if="cardMode.screensFromProofs" :detail="detail" />
  <div v-else class="pane">
    <div v-if="visual && key" class="shots">
      <ul class="keys" role="listbox" aria-label="Écrans clés" aria-orientation="horizontal">
        <li v-for="k in keys" :key="k.id" role="presentation">
          <button
            type="button" role="option" :aria-selected="k.id === key.id" :tabindex="k.id === key.id ? 0 : -1" :data-shot-key="k.id" :class="{ on: k.id === key.id }"
            @click="keyId = k.id" @keydown.right="moveKey(1, $event)" @keydown.left="moveKey(-1, $event)"
          >
            <span class="kn">{{ k.name }}</span>
            <span class="ks">
              <span v-if="stale(k)" class="tag warn"><UIcon name="i-lucide-triangle-alert" class="ic" />périmée</span>
              <span v-else class="tag mute"><UIcon name="i-lucide-check" class="ic" />à jour</span>
              <span v-if="review(k) === 'ok'" class="tag ok"><UIcon name="i-lucide-circle-check" class="ic" />validé</span>
              <span v-else-if="review(k) === 'retry'" class="tag human"><UIcon name="i-lucide-rotate-ccw" class="ic" />à revoir</span>
              <span v-else class="tag mute">non revu</span>
            </span>
          </button>
        </li>
      </ul>

      <section class="expect" aria-label="Ce qu'il faut vérifier">
        <h3>Ce qu'il faut vérifier</h3>
        <p>{{ key.expected }}</p>
      </section>

      <div class="ctrls">
        <div class="seg" role="group" aria-label="Appareil"><button v-for="o in key.devices" :key="o" type="button" :aria-pressed="device === o" :class="{ on: device === o }" @click="device = o"><UIcon :name="ico[o]!" class="ic" />{{ lbl[o] }}</button></div>
        <div class="seg" role="group" aria-label="Langue"><button v-for="o in key.langs" :key="o" type="button" :aria-pressed="lang === o" :class="{ on: lang === o }" @click="lang = o">{{ lbl[o] }}</button></div>
        <div class="seg" role="group" aria-label="Thème de l'écran"><button v-for="o in key.themes" :key="o" type="button" :aria-pressed="theme === o" :class="{ on: theme === o }" @click="theme = o"><UIcon :name="ico[o]!" class="ic" />{{ lbl[o] }}</button></div>
        <span class="gap" />
        <div class="seg" role="group" aria-label="Mode de comparaison">
          <button type="button" :aria-pressed="mode === 'side'" :class="{ on: mode === 'side' }" @click="mode = 'side'"><UIcon name="i-lucide-columns-2" class="ic" />Côte à côte</button>
          <button type="button" :aria-pressed="mode === 'slider'" :class="{ on: mode === 'slider' }" @click="mode = 'slider'"><UIcon name="i-lucide-move-horizontal" class="ic" />Curseur</button>
        </div>
      </div>

      <div v-if="isStale" class="stale" role="status">
        <UIcon name="i-lucide-triangle-alert" class="ic" />
        <span>Périmée : capturée au commit <span class="mono">{{ key.commit }}</span>, la branche est au commit <span class="mono">{{ visual.head }}</span>. Régénère les captures avant de valider.</span>
        <UButton label="Régénérer les captures" icon="i-lucide-refresh-cw" size="sm" color="warning" variant="soft" @click="regen" />
      </div>

      <!-- Avant | Après -->
      <div class="stage" :data-stale="isStale">
        <div v-if="mode === 'side'" class="pair">
          <figure>
            <div class="fr"><CardMockScreen :spec="key.before" :device="device" :lang="lang" :theme="theme" /><div v-if="isStale" class="hatch" /></div>
            <figcaption><b>Avant</b></figcaption>
          </figure>
          <figure>
            <div class="fr" :data-commenting="commenting && !isStale">
              <CardMockScreen v-if="commenting && !isStale" :spec="key.after" :device="device" :lang="lang" :theme="theme" :pins="pins" @pin="onPin" />
              <CardMockScreen v-else :spec="key.after" :device="device" :lang="lang" :theme="theme" :pins="pins" />
              <div v-if="isStale" class="hatch" />
            </div>
            <figcaption><b>Après</b> · <span class="mono">{{ key.commit }}</span></figcaption>
          </figure>
        </div>
        <figure v-else class="one">
          <div class="fr slider">
            <CardMockScreen :spec="key.before" :device="device" :lang="lang" :theme="theme" />
            <div class="top" :style="{ clipPath: `inset(0 0 0 ${pct}%)` }"><CardMockScreen :spec="key.after" :device="device" :lang="lang" :theme="theme" :pins="pins" /></div>
            <span class="handle" :style="{ left: `${pct}%` }" aria-hidden="true" />
            <div v-if="isStale" class="hatch" />
          </div>
          <label class="range">
            <span>Avant</span>
            <input v-model.number="pct" type="range" min="0" max="100" step="1" aria-label="Curseur avant / après" />
            <span>Après</span>
          </label>
        </figure>
        <p class="sim">Fil de fer simulé, pas une vraie capture.</p>
      </div>

      <!-- Revue -->
      <section class="review" aria-label="Revue de l'écran">
        <div class="rv">
          <UButton label="Valider cet écran" icon="i-lucide-check" :variant="review(key) === 'ok' ? 'solid' : 'outline'" color="success" :disabled="isStale" :aria-pressed="review(key) === 'ok'" @click="setRev('ok')" />
          <UButton label="À revoir" icon="i-lucide-rotate-ccw" :variant="review(key) === 'retry' ? 'solid' : 'outline'" color="warning" :disabled="isStale" :aria-pressed="review(key) === 'retry'" @click="setRev('retry')" />
          <UButton :label="commenting ? 'Fin du commentaire' : 'Commenter'" icon="i-lucide-map-pin" color="neutral" :variant="commenting ? 'solid' : 'outline'" :disabled="isStale" :aria-pressed="commenting" @click="commenting = !commenting; composer = null" />
        </div>
        <p v-if="isStale" class="why">Validation et commentaires désactivés : la capture ne correspond plus à la branche.</p>
        <p v-else-if="commenting" class="why">Clique sur le cadre « Après » pour poser un repère, ou écris un retour sans position ci-dessous.</p>

        <form v-if="composer" class="pinform" @submit.prevent="submitPin">
          <UIcon name="i-lucide-map-pin" class="ic" />
          <UInput v-model="text" class="grow" aria-label="Retour sur ce repère" :placeholder="`Retour au point ${composer.x} %, ${composer.y} % (Entrée pour ajouter)`" @keydown.esc.prevent="composer = null" />
          <UButton type="submit" label="Ajouter" size="sm" :disabled="!text.trim()" />
          <UButton label="Annuler" size="sm" color="neutral" variant="ghost" @click="composer = null" />
        </form>
        <form class="pinform" @submit.prevent="submitFree">
          <UIcon name="i-lucide-message-square" class="ic" />
          <UInput v-model="free" class="grow" aria-label="Commenter cet écran" placeholder="Commenter cet écran, sans position… (Entrée pour ajouter)" :disabled="isStale" />
          <UButton type="submit" label="Ajouter" size="sm" color="neutral" variant="outline" :disabled="isStale || !free.trim()" />
        </form>

        <ul v-if="listed.length" class="clist">
          <li v-for="r in listed" :key="r.c.id" :data-s="r.c.status">
            <span v-if="r.n" class="pn">{{ r.n }}</span><UIcon v-else name="i-lucide-message-square" class="ic" />
            <span class="ct">{{ r.c.text }}</span>
            <span class="cfg">{{ r.cfg }}</span>
            <span class="cs">{{ r.c.status === "draft" ? "brouillon" : "envoyé" }}</span>
            <UButton v-if="r.c.status === 'draft'" icon="i-lucide-trash-2" size="xs" color="neutral" variant="ghost" aria-label="Supprimer le brouillon" @click="removeArtComment(r.c.id)" />
          </li>
        </ul>
      </section>

      <div class="bar" :data-on="artDraftCount > 0">
        <UIcon name="i-lucide-messages-square" class="ic" />
        <span class="num"><b>{{ artDraftCount }}</b> {{ artDraftCount > 1 ? "retours en brouillon" : "retour en brouillon" }}</span>
        <UButton label="Renvoyer à la session" icon="i-lucide-send" size="sm" :disabled="artDraftCount === 0" @click="sendAll" />
      </div>

      <!-- Grille des configurations -->
      <section class="grid" aria-label="Toutes les configurations">
        <h3>Toutes les configurations</h3>
        <ul>
          <li v-for="c in combos" :key="`${c.d}${c.l}${c.t}`">
            <button type="button" :class="{ on: isCur(c) }" :aria-pressed="isCur(c)" :aria-label="`${lbl[c.d]}, ${lbl[c.l]}, ${lbl[c.t]}`" @click="pick(c)">
              <CardMockScreen :spec="key.after" :device="c.d" :lang="c.l" :theme="c.t" :scale="0.5" />
              <span class="cn">{{ lbl[c.d] }} · {{ lbl[c.l] }} · {{ lbl[c.t] }}</span>
            </button>
          </li>
        </ul>
      </section>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-images" class="big" />
      <p class="t">Pas encore de captures d'écran.</p>
      <p class="s">Après la construction, la session capture les écrans clés, avant et après, selon l'appareil, la langue et le thème. Chaque capture est rattachée à un commit : si la branche avance, la capture devient périmée et doit être régénérée avant d'être validée.</p>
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
.keys button:focus-visible, .seg button:focus-visible, .grid button:focus-visible, .range input:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.kn { font-size: 13.5px; font-weight: 600; }
.ks { display: flex; gap: 10px; font-size: 12px; }
.tag { display: inline-flex; align-items: center; gap: 4px; } .tag .ic { width: 12px; height: 12px; }
.tag.mute { color: var(--sk-ink3); } .tag.warn { color: var(--sk-warn); } .tag.ok { color: var(--sk-ok); } .tag.human { color: var(--sk-human); }
.expect { padding: 12px 14px; background: var(--sk-sunk); border-radius: var(--sk-radius); }
.expect h3 { margin: 0 0 4px; font-size: 14px; font-weight: 600; }
.expect p { margin: 0; font-size: 14.5px; line-height: 1.55; max-width: 70ch; }
.ctrls { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; } .gap { flex: 1; }
.seg { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; }
.seg button { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; background: none; border: 0; border-right: 1px solid var(--sk-line); font-size: 12.5px; color: var(--sk-ink2); cursor: pointer; }
.seg button:last-child { border-right: 0; }
.seg button:hover { background: var(--sk-sunk); color: var(--sk-ink); }
.seg button.on { background: color-mix(in oklab, var(--sk-accent) 16%, transparent); color: var(--sk-ink); font-weight: 600; }
.stale { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 12px; border: 1px solid color-mix(in oklab, var(--sk-warn) 50%, var(--sk-line)); background: color-mix(in oklab, var(--sk-warn) 10%, transparent); border-radius: var(--sk-radius); font-size: 13px; }
.stale > span { flex: 1; min-width: 220px; } .stale > .ic { color: var(--sk-warn); }
.stage { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 20px 12px; background: var(--sk-sunk); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.pair { display: flex; flex-wrap: wrap; gap: 28px; justify-content: center; }
figure { margin: 0; display: flex; flex-direction: column; align-items: center; gap: 8px; max-width: 100%; }
figcaption { font-size: 12.5px; color: var(--sk-ink2); }
.fr { position: relative; max-width: 100%; overflow: hidden; border-radius: 28px; }
.hatch { position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(135deg, color-mix(in oklab, var(--sk-warn) 28%, transparent) 0 6px, transparent 6px 14px); }
.slider { overflow: hidden; } .top { position: absolute; inset: 0; } .slider > :first-child { display: block; }
.handle { position: absolute; top: 0; bottom: 0; width: 2px; margin-left: -1px; background: var(--sk-accent); pointer-events: none; }
.range { display: flex; align-items: center; gap: 10px; font-size: 12.5px; color: var(--sk-ink2); width: min(100%, 320px); }
.range input { flex: 1; accent-color: var(--sk-accent); }
.sim { margin: 0; font-size: 12px; color: var(--sk-ink3); }
.review { display: flex; flex-direction: column; gap: 10px; }
.rv { display: flex; flex-wrap: wrap; gap: 8px; }
.why { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.pinform { display: flex; align-items: center; gap: 8px; max-width: 640px; } .grow { flex: 1; min-width: 0; }
.clist { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; max-width: 720px; }
.clist li { display: flex; align-items: flex-start; gap: 8px; font-size: 13px; line-height: 1.45; }
.clist .ct { flex: 1; min-width: 0; overflow-wrap: anywhere; } .cs, .cfg { font-size: 11.5px; color: var(--sk-ink3); }
.clist li[data-s="draft"] .cs { color: var(--sk-warn); } .clist li[data-s="sent"] .cs { color: var(--sk-ok); }
.pn { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; background: var(--sk-accent); color: var(--sk-on-accent); font-size: 11px; font-weight: 700; flex: none; }
.bar { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink2); }
.bar .num { margin-right: auto; } .bar[data-on="true"] { border-color: var(--sk-accent); color: var(--sk-ink); }
.grid { display: flex; flex-direction: column; gap: 10px; padding-top: 18px; border-top: 1px solid var(--sk-line); }
.grid h3 { margin: 0; font-size: 14px; font-weight: 600; }
.grid ul { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 12px; }
.grid button { display: flex; flex-direction: column; gap: 5px; align-items: flex-start; padding: 6px; background: none; border: 1px solid transparent; border-radius: var(--sk-radius); cursor: pointer; font-size: 12px; color: var(--sk-ink2); }
.grid button:hover { background: var(--sk-sunk); }
.grid button.on { border-color: var(--sk-accent); color: var(--sk-ink); background: color-mix(in oklab, var(--sk-accent) 8%, transparent); }
.empty { display: flex; flex-direction: column; gap: 8px; padding: 36px 4px; max-width: 60ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; line-height: 1.55; }
</style>
