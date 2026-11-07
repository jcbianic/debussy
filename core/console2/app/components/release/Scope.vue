<script setup lang="ts">
// Scope : la direction, les priorités classées, les tickets retenus et la ligne de budget. Geler crée les cartes.
import { SIZE_COST, budgetOf, estCost, estDays, freezeScope, scopeRows, type Release } from "~/utils/releases";
import { addObjective as _a, bumpBudget, moveObjective, toggleTicket } from "~/utils/releaseOps";
import { fmtNum } from "~/utils/releaseText";
const props = defineProps<{ release: Release }>();
const R = L.releases.scope;
const rel = useReleases();
const s = computed(() => props.release.state);
const rows = computed(() => scopeRows(s.value.scope, props.release.budget.usd));
const cost = computed(() => estCost(s.value));
const pu = computed(() => (cost.value / props.release.budget.usd) * 100);
const objName = computed(() => Object.fromEntries(s.value.scope.objectives.map((o) => [o.id, o.label])));
const byObj = computed(() => s.value.scope.objectives.map((o) => { const t = s.value.scope.tickets.filter((x) => x.obj === o.id && x.in); return { o, n: t.length, c: t.reduce((n, x) => n + SIZE_COST[x.size], 0) }; }));
const inCount = computed(() => s.value.scope.tickets.filter((t) => t.in).length);
const frozen = computed(() => s.value.scope.frozen);
const newObj = ref("");
const freeze = () => { freezeScope(s.value, rel.label.value); navigateTo(`/releases/${props.release.id}/grill`); };
const addObj = () => { rel.objective(props.release, newObj.value); newObj.value = ""; };
void _a; void budgetOf;
</script>

<template>
  <section v-if="release.live?.detail?.scope" class="r-panel">
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ L.releases.live.noSizes }}</p></div>
      <span v-if="release.live.detail.scope.agreedAt" class="r-pill" data-t="ok">{{ R.frozen(release.live.detail.scope.agreedAt.slice(0, 10)) }}</span><span v-else class="r-pill" data-t="you">{{ L.releases.status.you }}</span></div>
    <div class="r-pbody">
      <div class="r-field"><span class="r-cap">{{ R.direction }}</span><p style="margin: 0">{{ release.live.detail.scope.direction || "—" }}</p></div>
      <div class="r-list"><div v-for="t in release.live.detail.scope.tickets" :key="t.n" class="r-li"><span class="r-ic" :data-t="t.state === 'closed' ? 'ok' : undefined">{{ t.state === "closed" ? "✓" : "·" }}</span>
        <div><div style="font-weight: 600; overflow-wrap: anywhere">{{ t.title }}</div><div class="d"><span class="r-mono">#{{ t.n }}</span><template v-if="t.dept"> · {{ t.dept }}</template><template v-if="t.type"> · {{ t.type }}</template><template v-if="t.priority"> · {{ t.priority }}</template></div></div>
        <span class="r-pill" :data-t="t.pr === 'merged' ? 'ok' : t.pr === 'open' ? 'info' : undefined">{{ L.releases.live.pr[t.pr ?? 'none'] }}</span></div></div>
    </div>
  </section>
  <section v-else class="r-panel">
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <div class="r-row"><span v-if="frozen" class="r-pill" data-t="ok">{{ R.frozen(s.scope.frozenAt) }}</span><button v-else type="button" class="r-btn" data-k="human" :disabled="!inCount" @click="freeze">{{ R.freeze }}</button></div></div>
    <div class="r-pbody">
      <div class="r-field"><label class="r-cap" for="r-dir">{{ R.direction }}</label><input id="r-dir" v-model="s.scope.direction" type="text" :disabled="frozen"></div>
      <div class="r-scope">
        <div class="r-objs"><h4>{{ R.priorities }}</h4>
          <div v-for="({ o, n, c }, i) in byObj" :key="o.id" class="r-obj"><span class="rk">{{ i + 1 }}</span><div><b>{{ o.label }}</b><small>{{ R.ticketsN(n, fmtNum(c)) }}</small></div>
            <div class="r-grip" style="display: flex"><button type="button" :aria-label="R.up(o.label)" :disabled="i === 0 || frozen" @click="moveObjective(s, o.id, -1)">▲</button><button type="button" :aria-label="R.down(o.label)" :disabled="i === byObj.length - 1 || frozen" @click="moveObjective(s, o.id, 1)">▼</button></div></div>
          <form v-if="!frozen" class="r-addobj" @submit.prevent="addObj"><label for="r-newobj" class="sr-only">{{ R.newPriority }}</label><input id="r-newobj" v-model="newObj" :placeholder="R.newPriority" autocomplete="off"><button type="submit" class="r-btn" data-sm>{{ R.add }}</button></form>
          <div class="r-sec" style="margin-top: 6px"><h4>{{ R.budget }}</h4>
            <div class="r-mono" style="font-size: 16px; font-weight: 600">{{ fmtNum(cost) }} / {{ release.budget.usd }} $</div>
            <span class="r-bar"><i :data-tone="pu > 100 ? 'bad' : pu > 85 ? 'warn' : undefined" :style="{ width: Math.min(100, pu) + '%' }" /></span>
            <span class="r-cap">{{ R.approx(estDays(cost), release.budget.days) }}<template v-if="pu > 100"> · {{ R.over(fmtNum(cost - release.budget.usd)) }}</template></span>
            <div v-if="!frozen" class="r-row"><button type="button" class="r-btn" data-sm @click="bumpBudget(release, 5)">+5 $</button><button type="button" class="r-btn" data-sm @click="bumpBudget(release, -5)">−5 $</button></div></div>
        </div>
        <div>
          <div class="r-list">
            <template v-for="r in rows" :key="r.ticket.n">
              <div v-if="r.cutBefore" class="r-cut"><span>{{ R.cutline(release.budget.usd) }}</span><span>{{ R.cutHint }}</span></div>
              <div class="r-tk" :data-out="!r.ticket.in || undefined" :data-over="(r.ticket.in && r.over) || undefined">
                <button type="button" class="r-tg" role="switch" :aria-checked="r.ticket.in" :aria-label="R.inRelease(r.ticket.title)" :disabled="frozen" @click="toggleTicket(s, r.ticket.n)" />
                <span class="r-mono r-cap">#{{ r.ticket.n }}</span>
                <div style="min-width: 0"><div style="font-weight: 600; overflow-wrap: anywhere">{{ r.ticket.title }}</div><div class="d"><span class="r-chip">{{ objName[r.ticket.obj] }}</span> · {{ r.ticket.dept }} · {{ r.ticket.src }}</div></div>
                <span class="r-sz" :title="R.size">{{ r.ticket.size }}</span>
                <span class="r-mono r-cap" style="min-width: 56px; text-align: right">{{ r.cum === null ? "—" : fmtNum(r.cum) + " $" }}</span>
              </div>
            </template>
            <div v-if="!rows.length" class="r-empty">{{ R.empty }}</div>
          </div>
          <p class="r-cap" style="margin-top: 6px">{{ R.sizes(SIZE_COST.S, SIZE_COST.M, SIZE_COST.L) }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
