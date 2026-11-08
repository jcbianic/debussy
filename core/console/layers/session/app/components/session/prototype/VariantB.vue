<script setup lang="ts">
// PROTOTYPE, variante B « Groupes et aperçu » : une liste dense groupée (par fil, dossier, statut ou jour), chaque arbre déplié sous sa
// racine ; les filtres sont des menus dans la barre d'outils ; à droite, le rail montre l'aperçu de la session choisie (sa lignée,
// ses coûts, ses enfants). On « charge plus » d'arbres au lieu de tourner des pages.
import type { Capacity, SessionView } from "../../../utils/sessions";
import type { GroupKey, Node, SortKey } from "../../../utils/sessions-prototype";

const props = defineProps<{ sessions: SessionView[]; capacity?: Capacity; now: number }>();

const f = ref(emptyFilters());
const sortKey = ref<SortKey>("activity");
const dir = ref<"asc" | "desc">("desc");
const group = ref<GroupKey>("thread");
const limit = ref(10);

const forest = computed(() => buildForest(props.sessions));
const nodes = computed(() => walk(forest.value));
const byId = computed(() => new Map(nodes.value.map((n) => [n.s.id, n])));
const shown = computed(() => filterForest(sortForest(forest.value, { key: sortKey.value, dir: dir.value }), f.value));
const visible = computed(() => shown.value.slice(0, limit.value));
const groups = computed(() => groupRoots(visible.value, group.value));
watch(f, () => (limit.value = 10), { deep: true });

// Tout est déplié ; on replie à la main.
const folded = ref(new Set<string>());
const openSet = computed(() => new Set(nodes.value.filter((n) => n.children.length && !folded.value.has(n.s.id)).map((n) => n.s.id)));
const toggle = (id: string) => { const o = new Set(folded.value); if (o.has(id)) o.delete(id); else o.add(id); folded.value = o; };

const selectedId = ref(nodes.value.find((n) => n.s.status === "running")?.s.id ?? nodes.value[0]?.s.id ?? "");
const selected = computed(() => byId.value.get(selectedId.value));
const lineage = computed(() => {
  const chain: Node[] = [];
  const byName = new Map(nodes.value.map((n) => [n.s.name, n]));
  for (let n = selected.value; n; n = byName.get(n.s.owner)) chain.unshift(n);
  return chain;
});

const items = (k: "owners" | "statuses" | "models" | "threads") => facet(nodes.value, f.value, k).map((o) => ({ label: `${o.id} (${o.count})`, value: o.id }));
const SORT_ITEMS = SORTS.map((s) => ({ label: s.label, value: s.id }));
const chips = computed(() => (["owners", "statuses", "models", "threads"] as const).flatMap((k) => f.value[k].map((v) => ({ k, v }))));
const drop = (k: "owners" | "statuses" | "models" | "threads", v: string) => (f.value[k] = f.value[k].filter((x) => x !== v));
const CHIP: Record<string, string> = { owners: "owner", statuses: "statut", models: "modèle", threads: "fil" };
</script>

<template>
  <div class="proto-split">
    <div class="proto-split__main">
      <BaseToolbar>
        <BaseSearch v-model="f.query" label="Chercher une session" placeholder="Nom, ID, owner, fil, dossier…" />
        <USelectMenu v-model="f.owners" multiple :items="items('owners')" value-key="value" placeholder="Owner" icon="i-lucide-user-round" class="proto-menu" />
        <USelectMenu v-model="f.statuses" multiple :items="items('statuses')" value-key="value" placeholder="Statut" icon="i-lucide-activity" class="proto-menu" />
        <USelectMenu v-model="f.models" multiple :items="items('models')" value-key="value" placeholder="Modèle" icon="i-lucide-cpu" class="proto-menu" />
        <USelectMenu v-model="f.threads" multiple :items="items('threads')" value-key="value" placeholder="Fil" icon="i-lucide-spool" class="proto-menu" />
        <BaseCheck v-model="f.showClosed">Fermées</BaseCheck>
      </BaseToolbar>
      <BaseToolbar>
        <span class="proto-label">Grouper</span>
        <BaseSegmented v-model="group" :options="GROUPS" label="Grouper par" />
        <span class="proto-spacer" />
        <span class="proto-label">Trier</span>
        <USelect v-model="sortKey" :items="SORT_ITEMS" class="proto-menu" />
        <UButton size="sm" variant="outline" color="neutral" :icon="dir === 'desc' ? 'i-lucide-arrow-down-wide-narrow' : 'i-lucide-arrow-up-narrow-wide'"
                 :aria-label="dir === 'desc' ? 'Décroissant' : 'Croissant'" @click="dir = dir === 'desc' ? 'asc' : 'desc'" />
      </BaseToolbar>
      <div v-if="chips.length" class="proto-chips">
        <button v-for="c in chips" :key="c.k + c.v" type="button" class="proto-chip" @click="drop(c.k, c.v)">{{ CHIP[c.k] }} : {{ c.v }} <UIcon name="i-lucide-x" /></button>
        <button type="button" class="facet__clear" @click="f = emptyFilters()">tout effacer</button>
      </div>

      <BaseEmpty v-if="!groups.length">Aucune session ne correspond.</BaseEmpty>
      <section v-for="g in groups" :key="g.id" class="glist">
        <h2 class="glist__head"><span>{{ g.label }}</span><small>{{ g.count }} session(s) · {{ usd(g.total) }}</small></h2>
        <ul class="glist__rows">
          <li v-for="row in flatten(g.nodes, openSet)" :key="row.s.id" class="glist__row" :data-selected="row.s.id === selectedId || undefined"
              :data-dim="row.s.closed || row.context || undefined" :data-depth="row.depth" @click="selectedId = row.s.id">
            <span class="glist__status" :data-tone="statusTone(row.s.status)" :title="row.s.status" />
            <span class="glist__main">
              <SessionPrototypeTreeName :row="row" @toggle="toggle" />
              <span class="glist__meta">
                <span>{{ row.s.status }}<b v-if="row.s.pending" class="sess-pending">+{{ row.s.pending }}</b></span>
                <span>{{ row.s.model || "défaut" }}{{ row.s.effort ? ` · ${row.s.effort}` : "" }}</span>
                <span>{{ row.s.runs }} run(s)</span>
                <span>{{ duration(row.s.started_at, row.s.ended_at, now) }}</span>
                <span v-if="!row.depth && row.s.thread">fil {{ row.s.thread }}</span>
              </span>
            </span>
            <span class="glist__when">{{ ago(row.s.ended_at ?? row.s.started_at, now) }}</span>
            <span class="glist__cost num">{{ usd(row.s.cost_usd) }}<small v-if="row.descendants">Σ {{ usd(row.total) }}</small></span>
          </li>
        </ul>
      </section>
      <div v-if="shown.length > limit" class="proto-more">
        <UButton variant="outline" color="neutral" @click="limit += 10">Afficher 10 arbres de plus</UButton>
        <small>{{ visible.length }} arbres sur {{ shown.length }}</small>
      </div>
    </div>

    <aside class="proto-rail" aria-label="Aperçu de la session">
      <section v-if="selected" class="proto-card proto-peek">
        <h2 class="section-title">Aperçu</h2>
        <nav class="proto-lineage" aria-label="Lignée">
          <span class="proto-lineage__owner">{{ lineage[0]?.s.owner }}</span>
          <template v-for="n in lineage" :key="n.s.id">
            <UIcon name="i-lucide-chevron-right" />
            <button type="button" :aria-current="n.s.id === selectedId || undefined" @click="selectedId = n.s.id">{{ n.s.name }}</button>
          </template>
        </nav>
        <p class="proto-peek__title"><SessionStatus :status="selected.s.status" :pending="selected.s.pending" /><small v-if="selected.s.closed" class="sess-tag">fermée · {{ selected.s.closed_reason }}</small></p>
        <dl class="proto-dl">
          <dt>ID</dt><dd><BaseShortId :id="selected.s.id" /></dd>
          <dt>Modèle</dt><dd>{{ selected.s.model || "défaut" }}{{ selected.s.effort ? ` · ${selected.s.effort}` : "" }}</dd>
          <dt>Dossier</dt><dd :title="selected.s.cwd">{{ selected.s.cwd || "—" }}</dd>
          <dt>Fil</dt><dd>{{ selected.s.thread || "—" }}</dd>
          <dt>Runs</dt><dd>{{ selected.s.runs }}</dd>
          <dt>Démarrée</dt><dd>{{ shortTime(selected.s.started_at) }} · {{ duration(selected.s.started_at, selected.s.ended_at, now) }}</dd>
        </dl>
        <div class="proto-cost">
          <div class="proto-cost__row"><span>Cette session</span><b class="num">{{ usd(selected.s.cost_usd) }}</b></div>
          <div v-if="selected.descendants" class="proto-cost__row"><span>Avec ses {{ selected.descendants }} descendante(s)</span><b class="num">{{ usd(selected.total) }}</b></div>
          <meter v-if="selected.descendants" class="proto-meter" :value="selected.s.cost_usd" :max="selected.total || 1" />
        </div>
        <template v-if="selected.children.length">
          <h3 class="section-title">Enfants</h3>
          <ul class="proto-kids">
            <li v-for="c in selected.children" :key="c.s.id">
              <button type="button" @click="selectedId = c.s.id"><span class="glist__status" :data-tone="statusTone(c.s.status)" />{{ c.s.name.startsWith(`${c.s.owner}.`) ? c.s.name.slice(c.s.owner.length) : c.s.name }}</button>
              <span class="num">{{ usd(c.total) }}</span>
            </li>
          </ul>
        </template>
        <div class="proto-peek__actions">
          <UButton :to="`/sessions/${encodeURIComponent(selected.s.name)}`" icon="i-lucide-arrow-up-right">Ouvrir</UButton>
          <UButton variant="outline" color="neutral" icon="i-lucide-message-square" disabled>Écrire</UButton>
        </div>
      </section>
      <BaseEmpty v-else>Choisissez une session.</BaseEmpty>
    </aside>
  </div>
</template>
