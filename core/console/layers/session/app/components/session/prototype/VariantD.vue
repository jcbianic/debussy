<script setup lang="ts">
// PROTOTYPE, variante D « Sobre » : la table d'aujourd'hui, où les sessions créées par une session sont rangées sous leur mère, décalées
// à gauche ; une mère se replie et se déplie. Le rail de droite a deux états : sans sélection, l'état des sessions (ce qui tourne,
// attend, a échoué, ce que ça coûte) ; une ligne cliquée, l'aperçu de cette session.
import type { Capacity, SessionView } from "../../../utils/sessions";
import type { Node, SortKey } from "../../../utils/sessions-prototype";

const props = defineProps<{ sessions: SessionView[]; capacity?: Capacity; now: number }>();

type Quick = "all" | "live" | "held" | "attention" | "ended";
const QUICK: Record<Quick, string[]> = { all: [], live: ["running", "starting"], held: ["held"], attention: ["failed", "lost"], ended: ["done", "stopped"] };
const QUICK_OPTIONS = [{ id: "all" as const, label: "Toutes" }, { id: "live" as const, label: "En cours" }, { id: "attention" as const, label: "Échouées" }, { id: "ended" as const, label: "Terminées" }];
const quick = ref<Quick>("all");
const query = ref("");
const showClosed = ref(false);
const sort = ref<{ key: SortKey; dir: "asc" | "desc" }>({ key: "started", dir: "desc" });
const page = ref(1);
const size = ref(15);

const forest = computed(() => buildForest(props.sessions));
const nodes = computed(() => walk(forest.value));
const byId = computed(() => new Map(nodes.value.map((n) => [n.s.id, n])));
const byName = computed(() => new Map(nodes.value.map((n) => [n.s.name, n])));
const filters = computed(() => ({ ...emptyFilters(), query: query.value, showClosed: showClosed.value, statuses: QUICK[quick.value] }));
const shown = computed(() => filterForest(sortForest(forest.value, sort.value), filters.value));
const paged = computed(() => paginate(shown.value, page.value, size.value));
watch([filters, size], () => (page.value = 1));

// Repliées d'emblée, sauf les mères où quelque chose tourne ; un filtre ouvre les mères des sessions trouvées.
const open = ref(new Set(nodes.value.filter((n) => n.liveBelow).map((n) => n.s.id)));
const effectiveOpen = computed(() => new Set([...open.value, ...walk(shown.value).filter((n) => n.context).map((n) => n.s.id)]));
const toggle = (id: string) => { const o = new Set(open.value); if (o.has(id)) o.delete(id); else o.add(id); open.value = o; };
const rows = computed(() => flatten(paged.value.items, effectiveOpen.value));

function sortBy(key: SortKey) {
  sort.value = sort.value.key === key ? { key, dir: sort.value.dir === "desc" ? "asc" : "desc" } : { key, dir: key === "name" ? "asc" : "desc" };
}
const arrow = (key: SortKey) => (sort.value.key !== key ? "" : sort.value.dir === "desc" ? "i-lucide-arrow-down" : "i-lucide-arrow-up");

// La sélection : une ligne cliquée ; un second clic, la croix ou Échap reviennent à la vue d'ensemble.
const selectedId = ref("");
const selected = computed(() => byId.value.get(selectedId.value));
const select = (id: string) => (selectedId.value = selectedId.value === id ? "" : id);
const parent = computed(() => (selected.value ? byName.value.get(selected.value.s.owner) : undefined));
function onKey(e: KeyboardEvent) { if (e.key === "Escape") selectedId.value = ""; }
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));

// La vue d'ensemble : sur les sessions ouvertes.
const openSessions = computed(() => nodes.value.filter((n) => !n.s.closed));
const count = (q: Quick) => openSessions.value.filter((n) => QUICK[q].includes(n.s.status)).length;
const STATE: { id: Quick; label: string; tone: string }[] = [
  { id: "live", label: "En cours", tone: "active" }, { id: "held", label: "En attente", tone: "warn" },
  { id: "attention", label: "Échouées", tone: "bad" }, { id: "ended", label: "Terminées", tone: "ok" },
];
const pending = computed(() => openSessions.value.reduce((a, n) => a + n.s.pending, 0));
const running = computed(() => openSessions.value.filter((n) => QUICK.live.includes(n.s.status)).sort((a, b) => a.s.started_at.localeCompare(b.s.started_at)));
const failed = computed(() => openSessions.value.filter((n) => QUICK.attention.includes(n.s.status)).sort((a, b) => (b.s.ended_at ?? "").localeCompare(a.s.ended_at ?? "")).slice(0, 5));
const costSince = (ms: number) => nodes.value.filter((n) => props.now - Date.parse(n.s.started_at) < ms).reduce((a, n) => a + n.s.cost_usd, 0);
const cap = computed(() => props.capacity?.cap ?? 16); // les données fictives n'ont pas de plafond : 16
const pick = (n: Node) => (selectedId.value = n.s.id);
</script>

<template>
  <div class="proto-split">
    <div class="proto-split__main">
      <BaseToolbar>
        <BaseSearch v-model="query" label="Chercher une session" placeholder="Nom, ID, owner, fil, dossier…" />
        <BaseSegmented v-model="quick" :options="QUICK_OPTIONS" label="Statut" />
        <BaseCheck v-model="showClosed">Fermées</BaseCheck>
      </BaseToolbar>

      <BaseEmpty v-if="!rows.length">Aucune session ne correspond.</BaseEmpty>
      <div v-else class="table-wrap">
        <table class="table simple">
          <thead>
            <tr>
              <th><button type="button" class="proto-sort" @click="sortBy('status')">Statut <UIcon v-if="arrow('status')" :name="arrow('status')" /></button></th>
              <th><button type="button" class="proto-sort" @click="sortBy('name')">Nom <UIcon v-if="arrow('name')" :name="arrow('name')" /></button></th>
              <th>ID</th>
              <th>Fil</th>
              <th class="sess-cwd">Dossier · modèle</th>
              <th data-align="end"><button type="button" class="proto-sort" title="Trie les mères par leur coût et celui de leurs enfants" @click="sortBy('cost')">Coût <UIcon v-if="arrow('cost')" :name="arrow('cost')" /></button></th>
              <th><button type="button" class="proto-sort" @click="sortBy('started')">Démarrée <UIcon v-if="arrow('started')" :name="arrow('started')" /></button></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.s.id" :data-dim="row.s.closed || row.context || undefined" :data-child="row.depth || undefined"
                :data-selected="row.s.id === selectedId || undefined" :style="{ '--sk-depth': row.depth }" @click="select(row.s.id)">
              <td><SessionStatus :status="row.s.status" :pending="row.s.pending" /></td>
              <td>
                <span class="simple__name">
                  <button v-if="row.children.length" type="button" class="simple__fold" :aria-expanded="row.open" :aria-label="row.open ? 'Replier' : 'Déplier'" @click.stop="toggle(row.s.id)">
                    <UIcon :name="row.open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" />
                  </button>
                  <span v-else class="simple__leaf" />
                  <SessionLink :session="row.s" @click.stop />
                  <small v-if="row.children.length && !row.open" class="simple__kids">{{ row.descendants }}</small>
                </span>
              </td>
              <td><BaseShortId :id="row.s.id" /></td>
              <td>{{ row.s.thread || "—" }}</td>
              <td class="sess-cwd"><span :title="row.s.cwd">{{ row.s.cwd || "—" }}</span><small>{{ row.s.model || "défaut" }}{{ row.s.effort ? ` · ${row.s.effort}` : "" }}</small></td>
              <td data-align="end" class="num" :title="row.descendants ? `${usd(row.total)} avec ses enfants` : undefined">{{ usd(row.s.cost_usd) }}</td>
              <td class="num">{{ shortTime(row.s.started_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <SessionPrototypePager v-model:size="size" :page="paged" unit="sessions mères" @go="page = $event" />
    </div>

    <aside class="proto-rail" :aria-label="selected ? 'Aperçu de la session' : 'État des sessions'">
      <!-- Aucune sélection : l'état des sessions. -->
      <template v-if="!selected">
        <section class="proto-card">
          <h2 class="section-title">État des sessions</h2>
          <ul class="simple-state">
            <li v-for="st in STATE" :key="st.id">
              <button type="button" :aria-pressed="quick === st.id" @click="quick = quick === st.id ? 'all' : st.id">
                <span class="glist__status" :data-tone="st.tone" />{{ st.label }}<b class="num">{{ count(st.id) }}</b>
              </button>
            </li>
          </ul>
          <div class="simple-cap">
            <div class="proto-cost__row"><span>Capacité</span><b class="num">{{ count("live") }} / {{ cap }}</b></div>
            <meter class="proto-meter" :value="Math.min(count('live'), cap)" :max="cap" :high="cap - 0.5" :optimum="0" />
            <div class="proto-cost__row"><span>Messages en attente</span><b class="num">{{ pending }}</b></div>
          </div>
        </section>

        <section class="proto-card">
          <h2 class="section-title">Coût</h2>
          <div class="proto-cost__row"><span>Dernières 24 h</span><b class="num">{{ usd(costSince(864e5)) }}</b></div>
          <div class="proto-cost__row"><span>7 derniers jours</span><b class="num">{{ usd(costSince(7 * 864e5)) }}</b></div>
        </section>

        <section v-if="running.length" class="proto-card">
          <h2 class="section-title">En cours</h2>
          <ul class="proto-kids">
            <li v-for="n in running.slice(0, 5)" :key="n.s.id">
              <button type="button" @click="pick(n)"><span class="glist__status" data-tone="active" />{{ n.s.name }}</button>
              <span class="simple__muted">{{ duration(n.s.started_at, null, now) }}</span>
            </li>
          </ul>
          <button v-if="running.length > 5" type="button" class="facet__more" @click="quick = 'live'">et {{ running.length - 5 }} autres</button>
        </section>

        <section v-if="failed.length" class="proto-card">
          <h2 class="section-title">Échouées récemment</h2>
          <ul class="proto-kids">
            <li v-for="n in failed" :key="n.s.id">
              <button type="button" @click="pick(n)"><span class="glist__status" data-tone="bad" />{{ n.s.name }}</button>
              <span class="simple__muted">{{ ago(n.s.ended_at, now) }}</span>
            </li>
          </ul>
        </section>
      </template>

      <!-- Une session choisie : son aperçu. -->
      <section v-else class="proto-card proto-peek">
        <div class="proto-card__head">
          <h2 class="section-title">Aperçu</h2>
          <UButton size="xs" variant="ghost" color="neutral" icon="i-lucide-x" aria-label="Revenir à l'état des sessions" @click="selectedId = ''" />
        </div>
        <p class="proto-peek__name">{{ selected.s.name }}</p>
        <p class="proto-peek__title"><SessionStatus :status="selected.s.status" :pending="selected.s.pending" /><small v-if="selected.s.closed" class="sess-tag">fermée · {{ selected.s.closed_reason }}</small></p>
        <dl class="proto-dl">
          <dt>Créée par</dt>
          <dd><button v-if="parent" type="button" class="simple__link" @click="pick(parent)">{{ parent.s.name }}</button><template v-else>{{ selected.s.owner }}</template></dd>
          <dt>ID</dt><dd><BaseShortId :id="selected.s.id" /></dd>
          <dt>Modèle</dt><dd>{{ selected.s.model || "défaut" }}{{ selected.s.effort ? ` · ${selected.s.effort}` : "" }}</dd>
          <dt>Dossier</dt><dd :title="selected.s.cwd">{{ selected.s.cwd || "—" }}</dd>
          <dt>Fil</dt><dd>{{ selected.s.thread || "—" }}</dd>
          <dt>Runs</dt><dd>{{ selected.s.runs }}</dd>
          <dt>Démarrée</dt><dd>{{ shortTime(selected.s.started_at) }} · {{ duration(selected.s.started_at, selected.s.ended_at, now) }}</dd>
        </dl>
        <div class="proto-cost">
          <div class="proto-cost__row"><span>Coût</span><b class="num">{{ usd(selected.s.cost_usd) }}</b></div>
          <div v-if="selected.descendants" class="proto-cost__row"><span>Avec ses enfants</span><b class="num">{{ usd(selected.total) }}</b></div>
        </div>
        <template v-if="selected.children.length">
          <h3 class="section-title">Sessions créées ({{ selected.children.length }})</h3>
          <ul class="proto-kids">
            <li v-for="c in selected.children" :key="c.s.id">
              <button type="button" @click="pick(c)"><span class="glist__status" :data-tone="statusTone(c.s.status)" />{{ c.s.name }}</button>
              <span class="num">{{ usd(c.s.cost_usd) }}</span>
            </li>
          </ul>
        </template>
        <div class="proto-peek__actions">
          <UButton :to="`/sessions/${encodeURIComponent(selected.s.name)}`" icon="i-lucide-arrow-up-right">Ouvrir</UButton>
        </div>
      </section>
    </aside>
  </div>
</template>
