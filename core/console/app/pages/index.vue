<script setup lang="ts">
// Sessions : les sessions ouvertes, la capacité, de quoi en créer une. Relues par la coque (layouts/default.vue), même clé.
const api = useSessionsApi();
const { data: listing, error } = await useAsyncData("sessions", api.list);
useHead({ title: "Sessions · Debussy" });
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
    <p v-else-if="listing && !listing.sessions.length" class="empty">Aucune session ouverte.</p>
    <ul v-else class="rows" role="list">
      <li v-for="s in listing?.sessions" :key="s.id">
        <NuxtLink :to="`/sessions/${s.name}`" class="row" data-test="session-row">
          <span class="dot" :data-status="s.status" aria-hidden="true" />
          <span class="who"><b>{{ s.name }}</b><small>{{ s.cwd || "—" }} · {{ s.model }} · par {{ s.requested_by }}</small></span>
          <span class="meta num">
            <span v-if="s.pending">{{ s.pending }} en attente</span>
            <span>{{ s.runs }} run(s)</span>
            <span>{{ money(s.cost_usd) }}</span>
          </span>
          <span class="st" :data-status="s.status">{{ s.status }}</span>
        </NuxtLink>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.page { padding: 24px 28px 48px; max-width: 1100px; }
.phead { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.pmeta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 6px 0 0; font-size: 13px; color: var(--sk-ink2); }
.pause { padding: 0 8px; border: 1px solid var(--sk-warn); border-radius: 99px; color: var(--sk-warn); font: 600 11px/18px var(--sk-font-mono); }
.status { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-raised); }
.status.bad { border-color: var(--sk-bad); color: var(--sk-bad); }
.empty { padding: 28px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); color: var(--sk-ink2); text-align: center; }
.rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.row { display: flex; align-items: center; gap: 14px; padding: 12px 16px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); color: var(--sk-ink); text-decoration: none; }
.row:hover { border-color: var(--sk-line2); background: var(--sk-surface); }
.who { display: flex; flex-direction: column; min-width: 0; flex: 1; line-height: 1.25; }
.who b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.who small { color: var(--sk-ink2); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta { display: flex; gap: 14px; flex: none; font-size: 13px; color: var(--sk-ink2); }
.dot { flex: none; width: 9px; height: 9px; border-radius: 99px; background: var(--sk-ink3); }
.dot[data-status="running"], .dot[data-status="starting"] { background: var(--sk-accent); }
.dot[data-status="done"] { background: var(--sk-ok); } .dot[data-status="held"] { background: var(--sk-warn); }
.dot[data-status="failed"], .dot[data-status="lost"] { background: var(--sk-bad); }
.st { flex: none; min-width: 74px; text-align: center; padding: 2px 10px; border-radius: 99px; background: var(--sk-sunk); font: 600 11.5px/18px var(--sk-font-mono); }
.st[data-status="running"], .st[data-status="starting"] { background: var(--sk-accent); color: var(--sk-on-accent); }
.st[data-status="failed"], .st[data-status="lost"] { color: var(--sk-bad); }
@media (max-width: 700px) { .meta { display: none; } }
</style>
