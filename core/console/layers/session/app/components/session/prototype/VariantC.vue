<script setup lang="ts">
// PROTOTYPE, variante C « Chronologie » : chaque session est une barre sur une frise (de son départ à sa fin, ou jusqu'à maintenant),
// ses enfants dessous, dans la fenêtre choisie (6 h, 24 h, 4 j, 7 j). On voit qui a lancé qui, quand, combien de temps, en parallèle.
// À droite, le rail résume la fenêtre (coût par owner, statuts) et propose des vues toutes faites.
import type { Capacity, SessionView } from "../../../utils/sessions";
import type { Filters, Row, SortKey } from "../../../utils/sessions-prototype";

const props = defineProps<{ sessions: SessionView[]; capacity?: Capacity; now: number }>();

const WINDOWS = [{ id: "6h", label: "6 h", ms: 6 * 36e5 }, { id: "24h", label: "24 h", ms: 24 * 36e5 }, { id: "4d", label: "4 j", ms: 4 * 864e5 }, { id: "7d", label: "7 j", ms: 7 * 864e5 }] as const;
type WindowId = (typeof WINDOWS)[number]["id"];
const win = ref<WindowId>("6h");
const span = computed(() => WINDOWS.find((w) => w.id === win.value)!.ms);
const start = computed(() => props.now - span.value);

const f = ref(emptyFilters());
const sortKey = ref<SortKey>("started");
const page = ref(1);
const size = ref(15);

const forest = computed(() => buildForest(props.sessions));
const nodes = computed(() => walk(forest.value));
const end = (s: SessionView) => (s.ended_at ? Date.parse(s.ended_at) : props.now);
// Un arbre est dans la fenêtre si l'une de ses sessions la touche.
const inWindow = (n: { s: SessionView; children: { s: SessionView }[] }): boolean => end(n.s) >= start.value || n.children.some((c) => inWindow(c as typeof n));
const shown = computed(() => filterForest(sortForest(forest.value, { key: sortKey.value, dir: "desc" }), f.value).filter(inWindow));
const paged = computed(() => paginate(shown.value, page.value, size.value));
const folded = ref(new Set<string>());
const openSet = computed(() => new Set(nodes.value.filter((n) => n.children.length && !folded.value.has(n.s.id)).map((n) => n.s.id)));
const toggle = (id: string) => { const o = new Set(folded.value); if (o.has(id)) o.delete(id); else o.add(id); folded.value = o; };
const rows = computed(() => flatten(paged.value.items, openSet.value));
watch([f, win, size], () => (page.value = 1), { deep: true });

/** La place d'une barre sur la frise, en pourcentages (rognée à la fenêtre ; une barre trop courte garde un minimum visible). */
function bar(r: Row) {
  const a = Math.max(Date.parse(r.s.started_at), start.value);
  const b = Math.max(end(r.s), a);
  const from = ((a - start.value) / span.value) * 100;
  return { "--sk-bar-from": from.toFixed(2), "--sk-bar-span": Math.max(0.4, ((b - a) / span.value) * 100).toFixed(2) };
}
const cut = (r: Row) => Date.parse(r.s.started_at) < start.value;
/** Assez large pour porter son libellé. */
const wide = (r: Row) => Number(bar(r)["--sk-bar-span"]) > 9;

const ticks = computed(() => Array.from({ length: 7 }, (_, i) => {
  const t = new Date(start.value + (span.value * i) / 6);
  const hh = `${String(t.getUTCHours()).padStart(2, "0")}:${String(t.getUTCMinutes()).padStart(2, "0")}`;
  return { at: (i / 6) * 100, label: span.value > 36 * 36e5 ? dayLabel(t.toISOString()) : hh };
}));

const SORT_ITEMS = SORTS.map((s) => ({ label: s.label, value: s.id }));

// La synthèse de la fenêtre : ce qui l'a touchée.
const touched = computed(() => walk(shown.value).filter((n) => !n.context && end(n.s) >= start.value));
const byOwner = computed(() => {
  const m = new Map<string, number>();
  for (const n of touched.value) { const o = n.lineage.at(-1)!; m.set(o, (m.get(o) ?? 0) + n.s.cost_usd); }
  const rows = [...m].map(([id, cost]) => ({ id, cost })).sort((a, b) => b.cost - a.cost);
  return { rows, max: Math.max(1, ...rows.map((r) => r.cost)), total: rows.reduce((a, r) => a + r.cost, 0) };
});
const byStatus = computed(() => {
  const m = new Map<string, number>();
  for (const n of touched.value) m.set(n.s.status, (m.get(n.s.status) ?? 0) + 1);
  return [...m].map(([id, count]) => ({ id, count })).sort((a, b) => b.count - a.count);
});

const VIEWS: { id: string; label: string; icon: string; set: Partial<Filters> }[] = [
  { id: "all", label: "Tout", icon: "i-lucide-layers", set: {} },
  { id: "live", label: "Ce qui tourne", icon: "i-lucide-play", set: { statuses: ["running", "starting", "held"] } },
  { id: "bad", label: "À regarder", icon: "i-lucide-triangle-alert", set: { statuses: ["failed", "lost"] } },
  { id: "mine", label: "Lancées par moi", icon: "i-lucide-user-round", set: { owners: ["director"] } },
  { id: "cards", label: "Les cartes", icon: "i-lucide-square-kanban", set: { owners: ["cards"] } },
];
const view = ref("all");
const apply = (v: (typeof VIEWS)[number]) => { view.value = v.id; f.value = { ...emptyFilters(), query: f.value.query, ...v.set }; };
</script>

<template>
  <div class="proto-split">
    <div class="proto-split__main">
      <BaseToolbar>
        <BaseSearch v-model="f.query" label="Chercher une session" placeholder="Nom, ID, owner, fil, dossier…" />
        <BaseSegmented v-model="win" :options="WINDOWS" label="Fenêtre" />
        <span class="proto-spacer" />
        <span class="proto-label">Trier</span>
        <USelect v-model="sortKey" :items="SORT_ITEMS" class="proto-menu" />
      </BaseToolbar>

      <BaseEmpty v-if="!rows.length">Rien dans cette fenêtre.</BaseEmpty>
      <div v-else class="gantt">
        <div class="gantt__row gantt__row--head">
          <span class="gantt__name">Session</span>
          <span class="gantt__track">
            <span v-for="t in ticks" :key="t.at" class="gantt__tick" :style="{ '--sk-bar-from': t.at }">{{ t.label }}</span>
          </span>
          <span class="gantt__cost">Cumul</span>
        </div>
        <div v-for="row in rows" :key="row.s.id" class="gantt__row" :data-dim="row.s.closed || row.context || undefined">
          <span class="gantt__name"><SessionPrototypeTreeName :row="row" @toggle="toggle" /></span>
          <span class="gantt__track">
            <span class="gantt__bar" :style="bar(row)" :data-tone="statusTone(row.s.status)" :data-cut="cut(row) || undefined" :data-live="!row.s.ended_at || undefined"
                  :title="`${row.s.name} · ${row.s.status} · ${shortTime(row.s.started_at)} → ${row.s.ended_at ? shortTime(row.s.ended_at) : 'maintenant'} · ${usd(row.s.cost_usd)}`">
              <span v-if="wide(row)" class="gantt__label">{{ row.s.status }} · {{ duration(row.s.started_at, row.s.ended_at, now) }}</span>
            </span>
          </span>
          <span class="gantt__cost num">{{ usd(row.descendants ? row.total : row.s.cost_usd) }}</span>
        </div>
      </div>
      <SessionPrototypePager v-model:size="size" :page="paged" unit="arbres" @go="page = $event" />
    </div>

    <aside class="proto-rail" aria-label="Synthèse de la fenêtre">
      <section class="proto-card">
        <h2 class="section-title">Vues</h2>
        <div class="proto-views">
          <button v-for="v in VIEWS" :key="v.id" type="button" :aria-pressed="view === v.id" @click="apply(v)"><UIcon :name="v.icon" />{{ v.label }}</button>
        </div>
      </section>
      <section class="proto-card">
        <h2 class="section-title proto-card__head">Coût par owner <span class="num">{{ usd(byOwner.total) }}</span></h2>
        <p class="proto-note">L'owner de la racine : un enfant compte pour qui a lancé son arbre.</p>
        <ul class="proto-bars">
          <li v-for="o in byOwner.rows" :key="o.id">
            <button type="button" @click="f = { ...emptyFilters(), owners: [o.id] }; view = ''">{{ o.id }}</button>
            <meter :value="o.cost" :max="byOwner.max" class="proto-meter" />
            <span class="num">{{ usd(o.cost) }}</span>
          </li>
        </ul>
      </section>
      <section class="proto-card">
        <h2 class="section-title">Statuts dans la fenêtre</h2>
        <div class="proto-stack">
          <span v-for="s in byStatus" :key="s.id" :data-tone="statusTone(s.id)" :style="{ flexGrow: s.count }" :title="`${s.id} : ${s.count}`" />
        </div>
        <ul class="proto-legend">
          <li v-for="s in byStatus" :key="s.id"><span class="glist__status" :data-tone="statusTone(s.id)" />{{ s.id }} <b class="num">{{ s.count }}</b></li>
        </ul>
      </section>
    </aside>
  </div>
</template>
