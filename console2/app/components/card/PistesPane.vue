<script setup lang="ts">
import { useCardPistes } from "~/composables/card-detail/slices";
import type { Card, CardDetail, Device, Lang, Piste, ThemeMode } from "~/data/types";

const props = defineProps<{ card: Card; detail: CardDetail }>();
const { choosePiste, artComments, addArtComment, removeArtComment, sendArtComments, artDraftCount, demo, can, isSending } = useCardPistes(props.card.task);
const toast = useToast();

const set = computed(() => props.detail.pistes);
const pistes = computed(() => set.value?.pistes ?? []);
const chosen = computed(() => pistes.value.find((p) => p.id === set.value?.chosen));

const curId = ref(set.value?.chosen ?? pistes.value[0]?.id ?? "");
const cur = computed<Piste | undefined>(() => pistes.value.find((p) => p.id === curId.value) ?? pistes.value[0]);
const compare = ref(false);
const otherId = ref("");
const other = computed<Piste | undefined>(() => pistes.value.find((p) => p.id === otherId.value && p.id !== cur.value?.id) ?? pistes.value.find((p) => p.id !== cur.value?.id));
watch(pistes, () => { if (!cur.value) curId.value = pistes.value[0]?.id ?? ""; });

const idx = ref(0);
const device = ref<Device>("mobile");
const lang = ref<Lang>("fr");
const theme = ref<ThemeMode>("light");
const count = computed(() => {
  const a = cur.value?.screens.length ?? 0;
  return compare.value && other.value ? Math.max(a, other.value.screens.length) : a;
});
watch([curId, otherId, compare], () => { idx.value = 0; });
const specAt = (p: Piste | undefined) => p?.screens[Math.min(idx.value, (p?.screens.length ?? 1) - 1)];
function step(d: number) { if (count.value > 1) idx.value = (idx.value + d + count.value) % count.value; }
function onKey(e: KeyboardEvent) {
  if (e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLInputElement) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); } else if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
}

const devices = [{ label: "Mobile", value: "mobile", icon: "i-lucide-smartphone" }, { label: "Bureau", value: "desktop", icon: "i-lucide-monitor" }];
const langs = [{ label: "FR", value: "fr" }, { label: "EN", value: "en" }];
const themes = [{ label: "Clair", value: "light", icon: "i-lucide-sun" }, { label: "Sombre", value: "dark", icon: "i-lucide-moon" }];

const err = ref("");
const sending = computed(() => isSending("piste"));
async function choose(p: Piste) {
  if (sending.value) return;
  err.value = "";
  const r = await choosePiste(p.id);
  if (!r.ok) { err.value = r.message; toast.add({ title: "Choix non pris en compte", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: `Piste choisie : ${p.title}`, description: demo.value ? "Le cadrage retiendra cette direction." : "Lu à la prochaine itération de build : le choix ne relance rien.", color: "success", icon: "i-lucide-check" });
}
// Sur un cœur, le choix se fait une fois ; en démo mock, il se change.
const locked = (p: Piste) => (demo.value ? p.id === set.value?.chosen : !!set.value?.chosen || sending.value);

// Commentaires par piste
const drafts = reactive<Record<string, string>>({});
const forPiste = (id: string) => artComments.value.filter((c) => c.scope === "piste" && c.target === id);
function submit(id: string) {
  const t = (drafts[id] ?? "").trim();
  if (!t) return;
  addArtComment("piste", id, t);
  drafts[id] = "";
}
function sendAll() {
  const n = artDraftCount.value;
  sendArtComments();
  toast.add({ title: `${n} retour${n > 1 ? "s" : ""} renvoyé${n > 1 ? "s" : ""} à la session`, color: "success", icon: "i-lucide-send" });
}
const pisteName = (id: string) => pistes.value.find((p) => p.id === id)?.title ?? id;
</script>

<template>
  <div class="pane">
    <div v-if="set && pistes.length" class="pistes">
      <header class="head">
        <h2 class="q">{{ set.question }}</h2>
        <p class="state" :data-done="!!chosen">
          <UIcon :name="chosen ? 'i-lucide-circle-check' : 'i-lucide-scale'" class="ic" />
          <template v-if="chosen">Piste choisie : <b>{{ chosen.title }}</b></template>
          <template v-else>À départager</template>
        </p>
      </header>

      <div class="selrow">
        <div class="tabs" role="tablist" aria-label="Pistes">
          <button
            v-for="p in pistes" :key="p.id" type="button" role="tab" :aria-selected="p.id === cur?.id" :class="{ on: p.id === cur?.id }"
            @click="curId = p.id"
          >
            <UIcon v-if="p.id === set.chosen" name="i-lucide-circle-check" class="ic ok" />
            <span>{{ p.title }}</span>
          </button>
        </div>
        <UButton
          v-if="pistes.length > 1" label="Comparer" icon="i-lucide-columns-2" size="sm" color="neutral" :variant="compare ? 'solid' : 'outline'"
          :aria-pressed="compare" @click="compare = !compare"
        />
      </div>

      <div v-if="compare && other" class="cmpsel">
        <span>Comparer</span><b>{{ cur?.title }}</b><span>avec</span>
        <select :value="other?.id" aria-label="Piste de comparaison" class="sel" @change="otherId = ($event.target as HTMLSelectElement).value">
          <option v-for="p in pistes.filter((x) => x.id !== cur?.id)" :key="p.id" :value="p.id">{{ p.title }}</option>
        </select>
      </div>

      <!-- Une piste, ou deux côte à côte -->
      <div class="cols" :data-n="compare && other ? 2 : 1">
        <article v-for="p in (compare && other ? [cur!, other] : [cur!])" :key="p.id" class="piste" :data-chosen="p.id === set.chosen">
          <div class="ph">
            <h3>{{ p.title }}</h3>
            <UBadge v-if="p.recommended" label="Recommandée" color="primary" variant="subtle" size="sm" />
            <UBadge v-if="p.id === set.chosen" label="Choisie" color="success" variant="subtle" size="sm" icon="i-lucide-check" />
          </div>
          <p class="sum">{{ p.summary }}</p>
          <div class="pc">
            <div>
              <h4>Pour</h4>
              <ul><li v-for="(x, i) in p.pros" :key="i"><UIcon name="i-lucide-check" class="ic ok" /><span>{{ x }}</span></li></ul>
            </div>
            <div>
              <h4>Contre</h4>
              <ul><li v-for="(x, i) in p.cons" :key="i"><UIcon name="i-lucide-minus" class="ic bad" /><span>{{ x }}</span></li></ul>
            </div>
          </div>
          <div v-if="!p.screens.length && demo" class="noui">
            <UIcon name="i-lucide-layout-template" class="ic" />
            <span>Cette piste ne change pas l'interface.</span>
          </div>
        </article>
      </div>

      <!-- Explorateur d'écrans -->
      <section v-if="count > 0" class="explore" aria-label="Explorateur d'écrans" @keydown="onKey">
        <div class="ctrls">
          <div class="seg" role="group" aria-label="Appareil"><button v-for="o in devices" :key="o.value" type="button" :aria-pressed="device === o.value" :class="{ on: device === o.value }" @click="device = o.value as Device"><UIcon :name="o.icon" class="ic" />{{ o.label }}</button></div>
          <div class="seg" role="group" aria-label="Langue"><button v-for="o in langs" :key="o.value" type="button" :aria-pressed="lang === o.value" :class="{ on: lang === o.value }" @click="lang = o.value as Lang">{{ o.label }}</button></div>
          <div class="seg" role="group" aria-label="Thème de l'écran"><button v-for="o in themes" :key="o.value" type="button" :aria-pressed="theme === o.value" :class="{ on: theme === o.value }" @click="theme = o.value as ThemeMode"><UIcon :name="o.icon" class="ic" />{{ o.label }}</button></div>
        </div>

        <div class="stage" tabindex="0" aria-label="Écrans du parcours, flèches gauche et droite pour naviguer">
          <UButton icon="i-lucide-chevron-left" color="neutral" variant="ghost" aria-label="Écran précédent" :disabled="count < 2" @click="step(-1)" />
          <div class="shots" :data-n="compare && other ? 2 : 1">
            <figure v-for="p in (compare && other ? [cur!, other] : [cur!])" :key="p.id">
              <CardMockScreen v-if="specAt(p)" :spec="specAt(p)!" :device="device" :lang="lang" :theme="theme" />
              <div v-else class="none">Pas d'écran à cette étape</div>
              <figcaption v-if="specAt(p)"><b>{{ specAt(p)!.name }}</b><span v-if="compare && other"> · {{ p.title }}</span></figcaption>
            </figure>
          </div>
          <UButton icon="i-lucide-chevron-right" color="neutral" variant="ghost" aria-label="Écran suivant" :disabled="count < 2" @click="step(1)" />
        </div>
        <p class="pos num">Écran {{ Math.min(idx + 1, count) }} sur {{ count }} <span class="hint"><UKbd value="arrowleft" /> <UKbd value="arrowright" /> · fil de fer simulé</span></p>

        <ul class="thumbs" aria-label="Parcours">
          <li v-for="(s, i) in (cur?.screens ?? [])" :key="s.id">
            <button type="button" :class="{ on: i === idx }" :aria-label="`Écran ${i + 1} : ${s.name}`" :aria-current="i === idx" @click="idx = i">
              <CardMockScreen :spec="s" :device="device" :lang="lang" :theme="theme" :scale="0.5" />
              <span class="nm">{{ i + 1 }}. {{ s.name }}</span>
            </button>
          </li>
        </ul>
      </section>

      <!-- Actions et commentaires -->
      <section class="acts" aria-label="Décision et retours">
        <div v-for="p in (compare && other ? [cur!, other] : [cur!])" :key="p.id" class="act">
          <UButton
            v-if="can.piste" :label="p.id === set.chosen ? 'Piste choisie' : 'Choisir cette piste'" :icon="p.id === set.chosen ? 'i-lucide-check' : 'i-lucide-flag'"
            :loading="sending" :disabled="locked(p)" @click="choose(p)"
          />
          <p v-if="!demo && !set.chosen" class="note">Un seul choix. Il est lu à la prochaine itération de build : il ne bloque ni ne relance rien.</p>
          <form v-if="demo" class="cform" @submit.prevent="submit(p.id)">
            <UInput v-model="drafts[p.id]" :aria-label="`Commenter la piste ${p.title}`" :placeholder="`Un retour sur « ${p.title} »… (Entrée pour l'ajouter)`" class="grow" icon="i-lucide-message-square" />
            <UButton type="submit" label="Ajouter" size="sm" color="neutral" variant="outline" :disabled="!(drafts[p.id] ?? '').trim()" />
          </form>
          <ul v-if="demo && forPiste(p.id).length" class="clist">
            <li v-for="c in forPiste(p.id)" :key="c.id" :data-s="c.status">
              <UIcon name="i-lucide-message-square" class="ic" />
              <span class="ct">{{ c.text }}</span>
              <span class="cs">{{ c.status === "draft" ? "brouillon" : "envoyé" }}</span>
              <UButton v-if="c.status === 'draft'" icon="i-lucide-trash-2" size="xs" color="neutral" variant="ghost" aria-label="Supprimer le brouillon" @click="removeArtComment(c.id)" />
            </li>
          </ul>
        </div>
      </section>

      <p v-if="err" class="err" role="alert"><UIcon name="i-lucide-circle-alert" class="ic" />{{ err }}</p>
      <div v-if="demo" class="bar" :data-on="artDraftCount > 0">
        <UIcon name="i-lucide-messages-square" class="ic" />
        <span class="num"><b>{{ artDraftCount }}</b> {{ artDraftCount > 1 ? "retours en brouillon" : "retour en brouillon" }}</span>
        <UButton label="Renvoyer à la session" icon="i-lucide-send" size="sm" :disabled="artDraftCount === 0" @click="sendAll" />
      </div>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-split" class="big" />
      <p class="t">Aucune piste explorée pour cette tâche.</p>
      <p class="s">Une session de prototypage peut en proposer au cadrage.</p>
    </div>
  </div>
</template>

<style scoped>
.note { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--sk-ink3); max-width: 60ch; }
.err { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-bad); }
.pistes { display: flex; flex-direction: column; gap: 18px; }
.head { display: flex; flex-direction: column; gap: 6px; }
.q { margin: 0; font-size: 17px; font-weight: 600; line-height: 1.35; max-width: 62ch; text-wrap: balance; }
.state { margin: 0; display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-human); }
.state[data-done="true"] { color: var(--sk-ok); }
.ic { width: 14px; height: 14px; flex: none; } .ic.ok { color: var(--sk-ok); } .ic.bad { color: var(--sk-ink3); }
.selrow { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; border-bottom: 1px solid var(--sk-line); }
.tabs { display: flex; gap: 2px; flex-wrap: wrap; }
.tabs button { display: inline-flex; align-items: center; gap: 6px; padding: 8px 12px; background: none; border: 0; border-bottom: 2px solid transparent; margin-bottom: -1px; color: var(--sk-ink2); font-size: 13.5px; cursor: pointer; }
.tabs button:hover { color: var(--sk-ink); background: var(--sk-sunk); }
.tabs button.on { color: var(--sk-ink); font-weight: 600; border-bottom-color: var(--sk-accent); }
.tabs button:focus-visible, .seg button:focus-visible, .thumbs button:focus-visible, .stage:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.selrow > :last-child { margin-bottom: 6px; }
.cmpsel { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--sk-ink2); flex-wrap: wrap; }
.sel { background: var(--sk-surface); color: var(--sk-ink); border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); padding: 4px 8px; font-size: 13px; }
.sel:focus-visible { outline: 2px solid var(--sk-accent); }
.cols { display: grid; gap: 28px; grid-template-columns: minmax(0, 1fr); }
.cols[data-n="2"] { grid-template-columns: repeat(2, minmax(0, 1fr)); }
@media (max-width: 860px) { .cols[data-n="2"] { grid-template-columns: minmax(0, 1fr); } }
.piste { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.ph { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.ph h3 { margin: 0; font-size: 16px; font-weight: 600; text-wrap: balance; }
.sum { margin: 0; font-size: 14px; line-height: 1.55; color: var(--sk-ink2); max-width: 68ch; }
.pc { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 24px; margin-top: 4px; }
@media (max-width: 640px) { .pc { grid-template-columns: minmax(0, 1fr); } }
.pc h4 { margin: 0 0 6px; font-size: 12.5px; font-weight: 600; color: var(--sk-ink2); }
.pc ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
.pc li { display: flex; gap: 8px; align-items: flex-start; font-size: 13.5px; line-height: 1.45; }
.pc li .ic { margin-top: 2px; }
.noui { display: flex; align-items: center; gap: 8px; padding: 12px 14px; background: var(--sk-sunk); border-radius: var(--sk-radius); font-size: 13.5px; color: var(--sk-ink2); }

.explore { display: flex; flex-direction: column; gap: 10px; padding-top: 18px; border-top: 1px solid var(--sk-line); }
.ctrls { display: flex; flex-wrap: wrap; gap: 8px 14px; }
.seg { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; }
.seg button { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; background: none; border: 0; border-right: 1px solid var(--sk-line); font-size: 12.5px; color: var(--sk-ink2); cursor: pointer; }
.seg button:last-child { border-right: 0; }
.seg button:hover { background: var(--sk-sunk); color: var(--sk-ink); }
.seg button.on { background: color-mix(in oklab, var(--sk-accent) 16%, transparent); color: var(--sk-ink); font-weight: 600; }
.stage { display: flex; align-items: center; justify-content: center; gap: 6px; padding: 18px 8px; background: var(--sk-sunk); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); border-radius: var(--sk-radius); }
.shots { display: flex; gap: 24px; justify-content: center; flex-wrap: wrap; min-width: 0; }
.shots figure { margin: 0; display: flex; flex-direction: column; align-items: center; gap: 8px; max-width: 100%; }
.shots figcaption { font-size: 12.5px; color: var(--sk-ink2); }
.none { display: grid; place-items: center; width: 232px; height: 200px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); color: var(--sk-ink3); font-size: 12.5px; }
.pos { margin: 0; font-size: 12.5px; color: var(--sk-ink2); display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center; }
.hint { color: var(--sk-ink3); display: inline-flex; align-items: center; gap: 4px; }
.thumbs { margin: 0; padding: 0; list-style: none; display: flex; gap: 10px; overflow-x: auto; padding-bottom: 6px; }
.thumbs button { display: flex; flex-direction: column; gap: 5px; align-items: flex-start; padding: 6px; background: none; border: 1px solid transparent; border-radius: var(--sk-radius); cursor: pointer; color: var(--sk-ink2); font-size: 12px; }
.thumbs button:hover { background: var(--sk-sunk); }
.thumbs button.on { border-color: var(--sk-accent); color: var(--sk-ink); background: color-mix(in oklab, var(--sk-accent) 8%, transparent); }

.acts { display: flex; flex-direction: column; gap: 22px; padding-top: 18px; border-top: 1px solid var(--sk-line); }
.act { display: flex; flex-direction: column; gap: 10px; align-items: flex-start; }
.cform { display: flex; gap: 8px; width: 100%; max-width: 620px; } .grow { flex: 1; min-width: 0; }
.clist { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; width: 100%; max-width: 620px; }
.clist li { display: flex; align-items: flex-start; gap: 8px; font-size: 13px; line-height: 1.45; }
.clist .ct { flex: 1; min-width: 0; overflow-wrap: anywhere; } .cs { font-size: 11.5px; color: var(--sk-ink3); }
.clist li[data-s="draft"] .cs { color: var(--sk-warn); } .clist li[data-s="sent"] .cs { color: var(--sk-ok); }
.bar { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink2); }
.bar .num { margin-right: auto; } .bar[data-on="true"] { border-color: var(--sk-accent); color: var(--sk-ink); }
.empty { display: flex; flex-direction: column; gap: 8px; padding: 36px 4px; max-width: 56ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; line-height: 1.55; }
</style>
