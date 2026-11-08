<script setup lang="ts">
// Sessions : la vue d'ensemble. Chaque session avec ses caractéristiques (ID, owner, fil, dossier, modèle, coût), de quoi chercher,
// filtrer, en créer une. Relues par la coque (layouts/default.vue), même clé.
const api = useSessionsApi();
const { data: listing, error } = await useAsyncData("sessions", api.list);
useHead({ title: "Sessions · Debussy" });

const query = ref("");
const status = ref<StatusFilter>("all");
const showClosed = ref(false);
const rows = computed(() => filterSessions(listing.value?.sessions ?? [], { query: query.value, status: status.value, showClosed: showClosed.value }));
// Une liste vide est « aucune session ouverte » tant qu'aucun filtre ne la restreint ; avec un filtre, « aucune ne correspond ».
const narrowed = computed(() => !!query.value.trim() || status.value !== "all" || (showClosed.value && (listing.value?.sessions.length ?? 0) > 0));
const closedCount = computed(() => (listing.value?.sessions ?? []).filter((s) => s.closed).length);
const FILTERS: { id: StatusFilter; label: string }[] = [{ id: "all", label: "Toutes" }, { id: "live", label: "En cours" }, { id: "ended", label: "Terminées" }];
const money = (n: number) => `$${n.toFixed(2)}`;
</script>

<template>
  <div class="page">
    <header class="phead">
      <div>
        <h1>Sessions</h1>
        <p v-if="listing" class="pmeta" data-test="capacity">
          <span>{{ listing.capacity.running }}/{{ listing.capacity.cap }} en cours</span>
          <span>{{ listing.capacity.waiting }} message(s) en attente</span>
          <span v-if="listing.capacity.paused" class="pause">PAUSE</span>
        </p>
      </div>
      <SessionNew @created="(n: string) => navigateTo(`/sessions/${n}`)" />
    </header>

    <p v-if="error" class="status bad" role="alert"><UIcon name="i-lucide-unplug" class="size-4" />La passerelle ne répond pas.</p>
    <template v-else-if="listing">
      <div class="bar">
        <UInput v-model="query" icon="i-lucide-search" placeholder="Nom, ID, owner, fil, dossier…" class="search" aria-label="Chercher une session" data-test="search" />
        <div class="seg" role="group" aria-label="Statut">
          <button v-for="f in FILTERS" :key="f.id" type="button" :aria-pressed="status === f.id" @click="status = f.id">{{ f.label }}</button>
        </div>
        <label v-if="closedCount" class="closed"><input v-model="showClosed" type="checkbox" data-test="show-closed">Fermées ({{ closedCount }})</label>
      </div>

      <p v-if="!rows.length" class="empty">{{ narrowed ? "Aucune session ne correspond." : "Aucune session ouverte." }}</p>
      <div v-else class="tablewrap">
        <table class="tbl" data-test="sessions">
          <thead>
            <tr><th>Statut</th><th>Nom</th><th>ID</th><th>Owner</th><th>Fil</th><th>Dossier · modèle</th><th class="r">Coût</th><th>Démarrée</th></tr>
          </thead>
          <tbody>
            <tr v-for="s in rows" :key="s.id" :data-closed="s.closed || undefined" data-test="session-row">
              <td><span class="st" :data-status="s.status">{{ s.status }}</span><span v-if="s.pending" class="wait" :title="`${s.pending} message(s) en attente`">+{{ s.pending }}</span></td>
              <td class="nm"><NuxtLink :to="`/sessions/${s.name}`">{{ s.name }}</NuxtLink><small v-if="s.closed">fermée</small></td>
              <td class="mono id" :title="s.id">{{ shortId(s.id) }}</td>
              <td>{{ s.owner }}</td>
              <td>{{ s.thread || "—" }}</td>
              <td class="cwd"><span :title="s.cwd">{{ s.cwd || "—" }}</span><small>{{ s.model }}</small></td>
              <td class="r num">{{ money(s.cost_usd) }}</td>
              <td class="num">{{ shortTime(s.started_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page { padding: 24px 28px 48px; max-width: 1280px; }
.phead { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.pmeta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 6px 0 0; font-size: 13px; color: var(--sk-ink2); }
.pause { padding: 0 8px; border: 1px solid var(--sk-warn); border-radius: 99px; color: var(--sk-warn); font: 600 11px/18px var(--sk-font-mono); }
.status { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-raised); }
.status.bad { border-color: var(--sk-bad); color: var(--sk-bad); }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 14px; }
.search { width: min(340px, 100%); }
.seg { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; }
.seg button { padding: 5px 12px; border: 0; background: var(--sk-raised); color: var(--sk-ink2); font: inherit; font-size: 13px; cursor: pointer; }
.seg button + button { border-left: 1px solid var(--sk-line2); }
.seg button[aria-pressed="true"] { background: var(--sk-ink); color: var(--sk-ground); font-weight: 600; }
.closed { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); cursor: pointer; }
.empty { padding: 28px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); color: var(--sk-ink2); text-align: center; }
.tablewrap { overflow-x: auto; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); }
.tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.tbl th { padding: 9px 14px; text-align: left; white-space: nowrap; font: 600 10.5px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); background: var(--sk-surface); border-bottom: 1px solid var(--sk-line); }
.tbl td { padding: 10px 14px; border-bottom: 1px solid var(--sk-line); vertical-align: middle; white-space: nowrap; }
.tbl tbody tr:last-child td { border-bottom: 0; }
.tbl tbody tr:hover { background: var(--sk-surface); }
.tbl tr[data-closed] { opacity: .62; }
.r { text-align: right; }
.nm a { color: var(--sk-ink); font-weight: 600; text-decoration: none; } .nm a:hover { text-decoration: underline; text-underline-offset: 3px; }
.nm small, .cwd small { display: block; color: var(--sk-ink2); font-size: 11.5px; }
.id { color: var(--sk-ink2); font-size: 12px; }
.cwd span { display: block; max-width: 260px; overflow: hidden; text-overflow: ellipsis; }
.st { display: inline-block; min-width: 74px; text-align: center; padding: 2px 10px; border-radius: 99px; background: var(--sk-sunk); font: 600 11.5px/18px var(--sk-font-mono); }
.st[data-status="running"], .st[data-status="starting"] { background: var(--sk-accent); color: var(--sk-on-accent); }
.st[data-status="done"] { color: var(--sk-ok); } .st[data-status="held"] { color: var(--sk-warn); }
.st[data-status="failed"], .st[data-status="lost"] { color: var(--sk-bad); }
.wait { margin-left: 6px; font: 600 11px var(--sk-font-mono); color: var(--sk-warn); }
</style>
