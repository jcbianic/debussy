<script setup lang="ts">
// PROTOTYPE, variante A « Arbre et facettes » : une table arborescente (les enfants sous leur parent, dépliables), triable par ses
// en-têtes, paginée par arbre ; à droite, un rail de synthèse et des facettes à cocher (statut, owner, modèle, fil).
import type { Capacity, SessionView } from "../../../utils/sessions";
import type { Facet, SortKey, StatusGroup } from "../../../utils/sessions-prototype";

const props = defineProps<{ sessions: SessionView[]; capacity?: Capacity; now: number }>();

const f = ref(emptyFilters());
const sort = ref<{ key: SortKey; dir: "asc" | "desc" }>({ key: "activity", dir: "desc" });
const page = ref(1);
const size = ref(15);

const forest = computed(() => buildForest(props.sessions));
const nodes = computed(() => walk(forest.value));
const names = computed(() => new Set(props.sessions.map((s) => s.name)));
const shown = computed(() => filterForest(sortForest(forest.value, sort.value), f.value));
const matching = computed(() => walk(shown.value).filter((n) => !n.context));

// Déplié d'emblée : les arbres où quelque chose tourne. Quand un filtre cache des enfants, les ancêtres des sessions trouvées s'ouvrent.
const open = ref(new Set(nodes.value.filter((n) => n.liveBelow).map((n) => n.s.id)));
const effectiveOpen = computed(() => new Set([...open.value, ...walk(shown.value).filter((n) => n.context).map((n) => n.s.id)]));
const toggle = (id: string) => { const o = new Set(open.value); if (o.has(id)) o.delete(id); else o.add(id); open.value = o; };
const expandAll = () => (open.value = new Set(nodes.value.filter((n) => n.children.length).map((n) => n.s.id)));
const collapseAll = () => (open.value = new Set());

const paged = computed(() => paginate(shown.value, page.value, size.value));
const rows = computed(() => flatten(paged.value.items, effectiveOpen.value));
watch([f, size], () => (page.value = 1), { deep: true });

function sortBy(key: SortKey) {
  sort.value = sort.value.key === key ? { key, dir: sort.value.dir === "desc" ? "asc" : "desc" } : { key, dir: key === "name" ? "asc" : "desc" };
}
const arrow = (key: SortKey) => (sort.value.key !== key ? "i-lucide-chevrons-up-down" : sort.value.dir === "desc" ? "i-lucide-arrow-down" : "i-lucide-arrow-up");

// La rangée rapide de statuts : un raccourci vers la facette « statut ».
const quick = computed<StatusGroup | "all">({
  get: () => STATUS_GROUPS.find((g) => g.statuses.length === f.value.statuses.length && g.statuses.every((s) => f.value.statuses.includes(s)))?.id ?? "all",
  set: (v) => (f.value.statuses = v === "all" ? [] : [...STATUS_GROUPS.find((g) => g.id === v)!.statuses]),
});
const QUICK = [{ id: "all" as const, label: "Toutes" }, ...STATUS_GROUPS.map((g) => ({ id: g.id, label: g.label }))];

const KIND_ICON = { director: "i-lucide-user-round", engine: "i-lucide-cog", session: "i-lucide-git-fork" };
const facetOf = (k: Facet) => facet(nodes.value, f.value, k);
const owners = computed(() => facetOf("owners").map((o) => ({ ...o, icon: KIND_ICON[ownerKind(o.id, names.value)] }))
  .sort((a, b) => (a.icon === KIND_ICON.session ? 1 : 0) - (b.icon === KIND_ICON.session ? 1 : 0) || b.count - a.count));

const live = computed(() => props.sessions.filter((s) => !s.closed && ["running", "starting", "held"].includes(s.status)));
const attention = computed(() => props.sessions.filter((s) => !s.closed && ["failed", "lost"].includes(s.status)).length);
const pending = computed(() => props.sessions.reduce((a, s) => a + s.pending, 0));
const spent = computed(() => matching.value.reduce((a, n) => a + n.s.cost_usd, 0));
const today = computed(() => props.sessions.filter((s) => props.now - Date.parse(s.started_at) < 864e5).reduce((a, s) => a + s.cost_usd, 0));
const closedCount = computed(() => props.sessions.filter((s) => s.closed).length);
</script>

<template>
  <div class="proto-split">
    <div class="proto-split__main">
      <BaseToolbar>
        <BaseSearch v-model="f.query" label="Chercher une session" placeholder="Nom, ID, owner, fil, dossier…" />
        <BaseSegmented v-model="quick" :options="QUICK" label="Statut" />
        <span class="proto-spacer" />
        <UButton size="sm" variant="ghost" color="neutral" icon="i-lucide-list-tree" @click="expandAll">Tout déplier</UButton>
        <UButton size="sm" variant="ghost" color="neutral" icon="i-lucide-list" @click="collapseAll">Replier</UButton>
      </BaseToolbar>

      <BaseEmpty v-if="!rows.length">Aucune session ne correspond.</BaseEmpty>
      <div v-else class="table-wrap">
        <table class="table proto-tree">
          <thead>
            <tr>
              <th><button type="button" class="proto-sort" @click="sortBy('status')">Statut <UIcon :name="arrow('status')" /></button></th>
              <th><button type="button" class="proto-sort" @click="sortBy('name')">Session <UIcon :name="arrow('name')" /></button></th>
              <th>Owner</th>
              <th>Modèle</th>
              <th data-align="end">Runs</th>
              <th data-align="end">Coût</th>
              <th data-align="end"><button type="button" class="proto-sort" title="La session et toutes ses descendantes" @click="sortBy('cost')">Cumul <UIcon :name="arrow('cost')" /></button></th>
              <th>
                <button type="button" class="proto-sort" @click="sortBy('started')">Départ <UIcon :name="arrow('started')" /></button>
                <button type="button" class="proto-sort" @click="sortBy('activity')">Activité <UIcon :name="arrow('activity')" /></button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.s.id" :data-dim="row.s.closed || row.context || undefined" :data-depth="row.depth">
              <td><SessionStatus :status="row.s.status" :pending="row.s.pending" /></td>
              <td><SessionPrototypeTreeName :row="row" @toggle="toggle" /></td>
              <td class="proto-owner" :data-kind="ownerKind(row.s.owner, names)">
                <template v-if="!row.depth"><UIcon :name="KIND_ICON[ownerKind(row.s.owner, names)]" />{{ row.s.owner }}</template>
              </td>
              <td class="proto-model">{{ row.s.model || "défaut" }}<small v-if="row.s.effort"> · {{ row.s.effort }}</small></td>
              <td data-align="end" class="num">{{ row.s.runs }}</td>
              <td data-align="end" class="num">{{ usd(row.s.cost_usd) }}</td>
              <td data-align="end" class="num proto-total">{{ row.descendants ? usd(row.total) : "" }}</td>
              <td class="proto-when num">
                {{ shortTime(row.s.started_at) }}
                <small v-if="!row.s.ended_at">en cours · {{ duration(row.s.started_at, null, now) }}</small>
                <small v-else>{{ duration(row.s.started_at, row.s.ended_at, now) }} · {{ ago(row.s.ended_at, now) }}</small>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <SessionPrototypePager v-model:size="size" :page="paged" unit="arbres" :sessions="matching.length" @go="page = $event" />
    </div>

    <aside class="proto-rail" aria-label="Synthèse et filtres">
      <section class="proto-card">
        <h2 class="section-title">Maintenant</h2>
        <dl class="proto-stats">
          <div><dt>En cours</dt><dd>{{ live.length }}<small v-if="capacity">/{{ capacity.cap }}</small></dd></div>
          <div><dt>En attente</dt><dd>{{ pending }}</dd></div>
          <div :data-tone="attention ? 'bad' : undefined"><dt>À regarder</dt><dd>{{ attention }}</dd></div>
          <div><dt>Coût 24 h</dt><dd>{{ usd(today) }}</dd></div>
        </dl>
      </section>

      <section class="proto-card">
        <h2 class="section-title proto-card__head">
          Filtres
          <button v-if="activeCount(f)" type="button" class="facet__clear" @click="f = emptyFilters()">tout effacer ({{ activeCount(f) }})</button>
        </h2>
        <p class="proto-note">{{ matching.length }} session(s) · {{ usd(spent) }}</p>
        <SessionPrototypeFacet v-model="f.statuses" title="Statut" :options="facetOf('statuses').sort((a, b) => STATUS_ORDER.indexOf(a.id) - STATUS_ORDER.indexOf(b.id))" />
        <SessionPrototypeFacet v-model="f.owners" title="Owner (et sa descendance)" :options="owners" :limit="5" />
        <SessionPrototypeFacet v-model="f.models" title="Modèle" :options="facetOf('models')" />
        <SessionPrototypeFacet v-model="f.threads" title="Fil" :options="facetOf('threads')" :limit="6" />
        <BaseCheck v-if="closedCount" v-model="f.showClosed">Montrer les fermées ({{ closedCount }})</BaseCheck>
      </section>
    </aside>
  </div>
</template>
