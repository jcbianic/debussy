<script setup lang="ts">
// Machine et cloud : les slots occupés (un carré par session, coloré par modèle), la file avec sa raison, la pression CPU et mémoire,
// les sessions cloud et le budget. Répond à « où ça tourne, qu'est-ce qui attend, et faut-il déplacer quelque chose ? »
const { gw, all, maxSlots, pressure, cloudCfg, cloudSpent, runOnCloud, repatriate } = useControl();
const { show, hide } = useChartTip();
const localLive = computed(() => all.value.filter(occupiesSlot));
const cloudLive = computed(() => all.value.filter((s) => s.where === "cloud" && isLive(s)));
const queued = computed(() => all.value.filter((s) => s.state === "queued"));
const lvl = (p: number) => (p >= 90 ? "bad" : p >= 70 ? "warn" : "ok");
const tipOf = (s: (typeof all.value)[number]) => ({ title: `${s.id} · ${ACTIVITY_LABEL[s.activity]}`, rows: [{ label: "Modèle", value: MODEL_LABEL[s.model], color: `var(--m-${s.model})` }, { label: "Tâche", value: s.task || "hors tâche" }, { label: "Coût", value: usd(s.cost) }, { label: "État", value: CTL_STATE_LABEL[s.state] }] });
const cloudPct = computed(() => Math.round((cloudSpent.value / cloudCfg.budgetDay) * 100));
</script>

<template>
  <ControlCard title="Machine et cloud" hint="Où tournent les sessions, ce qui attend, et pourquoi. Pour décider de déplacer.">
    <p v-if="!gw.has('sessions')" class="empty">Les slots et la file arrivent avec le cœur : il ne liste pas encore les sessions.</p>
    <div v-else class="cols">
      <div class="col">
        <h3><i class="lc" style="background: var(--loc-local)" />Cette machine <small class="num">{{ localLive.length }} / {{ maxSlots ?? '—' }} slots</small></h3>
        <div class="slots" role="list" aria-label="Slots de la machine">
          <span v-for="s in localLive" :key="s.id" role="listitem" class="slot" :data-wait="s.state === 'waiting-human' || undefined" :style="{ background: `var(--m-${s.model})` }" :aria-label="`${s.id} ${MODEL_LABEL[s.model]}`" @pointermove="show($event, tipOf(s))" @pointerleave="hide" />
          <span v-for="n in Math.max(0, (maxSlots ?? 0) - localLive.length)" :key="'f' + n" role="listitem" class="slot free" aria-label="Slot libre" />
        </div>
        <p class="leg"><span v-for="m in MODELS" :key="m"><i :style="{ background: `var(--m-${m})` }" />{{ MODEL_LABEL[m] }}</span><span><i class="ring" />attend l'humain</span></p>
        <template v-if="gw.has('host')">
          <div class="mt"><span>CPU</span><div class="tr"><i :data-lvl="lvl(pressure.cpu)" :style="{ width: pressure.cpu + '%' }" /></div><b class="num">{{ pressure.cpu }} %</b></div>
          <div class="mt"><span>Mémoire</span><div class="tr"><i :data-lvl="lvl(pressure.mem)" :style="{ width: pressure.mem + '%' }" /></div><b class="num">{{ pressure.mem }} %</b></div>
        </template>
        <h4>File d'attente <small class="num">{{ queued.length }}</small></h4>
        <p v-if="!queued.length" class="none">Rien n'attend.</p>
        <ul v-else class="q" role="list">
          <li v-for="s in queued" :key="s.id">
            <span class="w"><b>{{ ACTIVITY_LABEL[s.activity] }}</b> <span class="mono id">{{ s.id }}</span><small>{{ s.task || "hors tâche" }} · attend : {{ QUEUE_LABEL[s.queueReason ?? "ceiling"] }}</small></span>
            <UButton v-if="!gw.live.value" label="Lancer sur le cloud" icon="i-lucide-cloud-upload" size="sm" color="neutral" variant="outline" @click="runOnCloud(s.id)" />
          </li>
        </ul>
      </div>

      <div class="col">
        <h3><i class="lc" style="background: var(--loc-cloud)" />Cloud <small class="num">{{ cloudLive.length }} / {{ cloudCfg.maxSessions }} sessions</small></h3>
        <div class="slots" role="list" aria-label="Sessions cloud">
          <span v-for="s in cloudLive" :key="s.id" role="listitem" class="slot" :data-wait="s.state === 'waiting-human' || undefined" :style="{ background: `var(--m-${s.model})` }" :aria-label="`${s.id} ${MODEL_LABEL[s.model]}`" @pointermove="show($event, tipOf(s))" @pointerleave="hide" />
          <span v-for="n in Math.max(0, cloudCfg.maxSessions - cloudLive.length)" :key="'c' + n" role="listitem" class="slot free" aria-label="Place libre" />
        </div>
        <div class="mt"><span>Budget du jour</span><div class="tr"><i :data-lvl="cloudPct >= 90 ? 'bad' : cloudPct >= 70 ? 'warn' : 'ok'" :style="{ width: Math.min(100, cloudPct) + '%' }" /></div><b class="num">{{ usd(cloudSpent) }} / {{ usd(cloudCfg.budgetDay, 0) }}</b></div>
        <h4>Sessions cloud actives</h4>
        <p v-if="!cloudLive.length" class="none">Aucune.</p>
        <ul v-else class="q" role="list">
          <li v-for="s in cloudLive" :key="s.id">
            <span class="w"><b>{{ ACTIVITY_LABEL[s.activity] }}</b> <span class="mono id">{{ s.id }}</span><small>{{ s.task || "hors tâche" }} · {{ MODEL_LABEL[s.model] }} · {{ usd(s.cost) }}</small></span>
            <UButton v-if="!gw.live.value" label="Rapatrier" icon="i-lucide-cloud-download" size="sm" color="neutral" variant="outline" @click="repatriate(s.id)" />
          </li>
        </ul>
      </div>
    </div>
  </ControlCard>
</template>

<style scoped>
.empty, .none { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 22px 32px; }
.col { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
h3 { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 14px; } h3 small { margin-left: auto; font-weight: 500; color: var(--sk-ink3); font-size: 12.5px; }
h4 { display: flex; gap: 8px; margin: 6px 0 0; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.lc { width: 10px; height: 10px; border-radius: 3px; }
.slots { display: flex; flex-wrap: wrap; gap: 6px; }
.slot { width: 26px; height: 26px; border-radius: 5px; } .slot[data-wait] { box-shadow: 0 0 0 2px var(--sk-raised), 0 0 0 4px var(--sk-human); }
.slot.free { background: var(--sk-sunk); border: 1px dashed var(--sk-line2); }
.leg { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 0; font-size: 12px; color: var(--sk-ink3); } .leg span { display: inline-flex; align-items: center; gap: 5px; }
.leg i { width: 9px; height: 9px; border-radius: 2px; } .leg .ring { background: none; box-shadow: 0 0 0 1.5px var(--sk-human); }
.mt { display: grid; grid-template-columns: 96px minmax(40px, 1fr) auto; align-items: center; gap: 10px; font-size: 12.5px; color: var(--sk-ink2); } .mt b { color: var(--sk-ink); font-weight: 600; text-align: right; }
.tr { height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .tr i { display: block; height: 100%; background: var(--sk-ok); } .tr i[data-lvl="warn"] { background: var(--sk-warn); } .tr i[data-lvl="bad"] { background: var(--sk-bad); }
.q { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; } .q li { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 8px 0; border-top: 1px solid var(--sk-line); font-size: 13.5px; }
.w { display: flex; flex-direction: column; min-width: 0; } .w small { color: var(--sk-ink3); font-size: 12px; } .id { font-size: 11.5px; color: var(--sk-ink3); margin-left: 4px; }
</style>
