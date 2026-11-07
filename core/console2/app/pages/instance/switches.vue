<script setup lang="ts">
import type { Receipt } from "@contract";
import type { LineView, ReleaseCommand } from "../../../contract-guildery/releases";
import { BUDGET_CHOICES, BUDGET_LEVELS, SWITCHES, SWITCH_ORDER, budgetCommand, budgetForm, haltOf, isoToParis, lineCommand, lineMeta, switchCommand, type BudgetForm } from "~/utils/switches";

const { gw } = useConsole();
const { view, error, busy, live, can, act } = useSwitches();
useHead({ title: computed(() => `${L.switches.page} · ${brandNameOf(gw.snapshot.value)}`) });
const toast = useToast();

// Un geste grave se confirme sur place (deux temps), comme le confirm() de la page de la v1 ; Discord et les gestes sans risque partent tout de suite.
const asking = ref<string>("");
const halt = computed(() => (view.value ? haltOf(view.value) : null));
const clock = (iso?: string) => (iso ? new Date(iso).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "");

async function run(key: string, command: ReleaseCommand, ok: string) {
  asking.value = "";
  const r: Receipt = await act(key, command);
  toast.add(r.ok ? { title: ok, icon: "i-lucide-check", color: "success" } : { title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
function toggle(name: (typeof SWITCH_ORDER)[number], enabled: boolean) {
  const meta = SWITCHES[name];
  // Couper une chose qui marche est le geste grave ; la relancer ne se confirme pas.
  if (!enabled && meta.confirm && asking.value !== name) { asking.value = name; return; }
  void run(name, switchCommand(name, enabled), enabled ? meta.resume : meta.cut);
}
const isOn = (name: (typeof SWITCH_ORDER)[number]) => view.value?.switches.find((s) => s.name === name);
// « Reprendre » reste offert tant que l'arrêt dur du quota dure, même sans pause posée.
const pauseResumable = computed(() => !!halt.value);
// Une ligne de production : le même geste, l'arrêt se confirme toujours.
const lineKey = (l: LineView) => `line:${l.line}`;
function toggleLine(l: LineView, enabled: boolean) {
  const meta = lineMeta(l.line);
  if (!enabled && asking.value !== lineKey(l)) { asking.value = lineKey(l); return; }
  void run(lineKey(l), lineCommand(l.line, enabled), enabled ? meta.resume : meta.cut);
}

// La consigne de budget : les échéances par défaut sont les remises à zéro du quota (celles de la page de la v1), sinon dans 5 h.
const defaults = () => {
  const q = gw.snapshot.value?.quota;
  const at = (iso?: string) => isoToParis(iso ?? new Date(Date.now() + 5 * 3600e3).toISOString());
  return { week: at(q?.sevenDay?.resetsAt), fiveHour: at(q?.fiveHour?.resetsAt) };
};
const form = ref<BudgetForm | null>(null);
watch(() => view.value?.rev, () => { if (!form.value || !touched.value) form.value = budgetForm(view.value?.budget, defaults()); }, { immediate: true });
const touched = ref(false);
const burn = computed(() => form.value && (form.value.week.mode === "burn" || form.value.fiveHour.mode === "burn"));
const level = (key: "week" | "fiveHour") => view.value?.budget?.[key];
async function applyBudget() {
  if (!form.value) return;
  const built = budgetCommand(form.value);
  if ("error" in built) { toast.add({ title: built.error, icon: "i-lucide-triangle-alert", color: "warning" }); return; }
  await run("budget", built.command, L.switches.budget.applied);
  touched.value = false;
  form.value = budgetForm(view.value?.budget, defaults());
}
</script>

<template>
  <div class="page">
    <header class="bar"><div><h1>{{ L.switches.page }}</h1><p>{{ L.switches.intro }}</p></div></header>

    <p v-if="!live" class="m" role="status">{{ L.switches.demo }}</p>
    <p v-else-if="error && !view" class="m" role="alert">{{ L.switches.readFailed(error) }}</p>
    <p v-else-if="!view" class="m" role="status">{{ L.switches.loading }}</p>
    <template v-else>
      <p v-if="error" class="m" role="alert">{{ L.switches.readFailed(error) }}</p>

      <div v-if="halt" class="halt" role="alert"><UIcon name="i-lucide-octagon-pause" class="size-5" /><div><b>{{ halt.label }}</b><small>{{ halt.text }} <template v-if="halt.since">· {{ L.switches.since(clock(halt.since)) }}</template></small></div></div>
      <div v-if="view.hardstop.on" class="note" role="status"><b>{{ L.switches.hardstop }}</b> {{ L.switches.hardstopText }}</div>

      <section class="sec" aria-label="Interrupteurs">
        <div v-for="name in SWITCH_ORDER" :key="name" class="field" :data-off="isOn(name)?.enabled === false || undefined">
          <div class="fl">
            <b>{{ SWITCHES[name].label }}</b>
            <small>{{ isOn(name)?.enabled === false ? SWITCHES[name].off : SWITCHES[name].on }}<template v-if="isOn(name)?.since && isOn(name)?.enabled === false"> · {{ L.switches.since(clock(isOn(name)?.since)) }}</template></small>
            <small v-if="asking === name" class="ask" role="alert">{{ SWITCHES[name].confirm }}</small>
          </div>
          <div class="acts">
            <template v-if="isOn(name)?.enabled !== false && !(name === 'pause' && pauseResumable)">
              <template v-if="asking === name">
                <UButton :label="L.switches.confirm" color="error" size="sm" :loading="busy[name]" @click="toggle(name, false)" />
                <UButton :label="L.switches.cancel" color="neutral" variant="ghost" size="sm" @click="asking = ''" />
              </template>
              <UButton v-else :label="SWITCHES[name].cut" color="neutral" variant="outline" size="sm" :disabled="!can('switch-set')" :loading="busy[name]" @click="toggle(name, false)" />
            </template>
            <UButton v-else :label="SWITCHES[name].resume" color="primary" size="sm" :disabled="!can('switch-set')" :loading="busy[name]" @click="toggle(name, true)" />
          </div>
        </div>
      </section>

      <section v-if="view.lines.length" class="sec" aria-label="Lignes de production">
        <h2>{{ L.switches.lines }}</h2>
        <p class="lead">{{ L.switches.linesIntro }}</p>
        <div v-for="l in view.lines" :key="l.line" class="field" :data-off="!l.enabled || undefined">
          <div class="fl">
            <b>{{ l.label }}</b>
            <small>{{ l.enabled ? lineMeta(l.line).on : lineMeta(l.line).off }}<template v-if="!l.enabled && l.since"> · {{ L.switches.since(clock(l.since)) }}</template></small>
            <small v-if="!l.enabled && l.text">{{ l.text }}</small>
            <small v-if="asking === lineKey(l)" class="ask" role="alert">{{ lineMeta(l.line).confirm }}</small>
          </div>
          <div class="acts">
            <template v-if="l.enabled">
              <template v-if="asking === lineKey(l)">
                <UButton :label="L.switches.confirm" color="error" size="sm" :loading="busy[lineKey(l)]" @click="toggleLine(l, false)" />
                <UButton :label="L.switches.cancel" color="neutral" variant="ghost" size="sm" @click="asking = ''" />
              </template>
              <UButton v-else :label="lineMeta(l.line).cut" color="neutral" variant="outline" size="sm" :disabled="!can('line-set')" :loading="busy[lineKey(l)]" @click="toggleLine(l, false)" />
            </template>
            <UButton v-else :label="lineMeta(l.line).resume" color="primary" size="sm" :disabled="!can('line-set')" :loading="busy[lineKey(l)]" @click="toggleLine(l, true)" />
          </div>
        </div>
      </section>

      <section class="sec" aria-label="Gestes">
        <h2>{{ L.switches.actions }}</h2>
        <div class="field"><div class="fl"><b>{{ L.switches.wake }}</b><small>{{ halt ? L.switches.wakeHalted : L.switches.wakeHint }}</small></div>
          <UButton :label="L.switches.wake" icon="i-lucide-alarm-clock" color="neutral" variant="outline" size="sm" :disabled="!can('wake') || !!halt" :loading="busy.wake" @click="run('wake', { kind: 'wake' }, L.switches.done)" /></div>
        <div class="field"><div class="fl"><b>{{ L.switches.quota }}</b><small>{{ L.switches.quotaHint }}</small></div>
          <UButton :label="L.switches.quota" icon="i-lucide-gauge" color="neutral" variant="outline" size="sm" :disabled="!can('quota-reread')" :loading="busy.quota" @click="run('quota', { kind: 'quota-reread' }, L.switches.done)" /></div>
        <div class="field"><div class="fl"><b>{{ L.switches.gh }}</b><small>{{ L.switches.ghHint }}</small></div>
          <UButton :label="L.switches.gh" icon="i-lucide-refresh-cw" color="neutral" variant="outline" size="sm" :disabled="!can('gh-refresh')" :loading="busy.gh" @click="run('gh', { kind: 'gh-refresh' }, L.switches.done)" /></div>
      </section>

      <section v-if="form" class="sec" aria-label="Consigne de budget" @input.capture="touched = true" @click.capture="touched = true">
        <h2>{{ L.switches.budget.title }}</h2>
        <p class="lead">{{ L.switches.budget.intro }}</p>
        <div v-for="lv in BUDGET_LEVELS" :key="lv.key" class="lvl">
          <h3>{{ lv.label }}
            <small v-if="level(lv.key) && level(lv.key)!.mode !== 'normal'">· {{ level(lv.key)!.active ? L.switches.budget.inForce(BUDGET_CHOICES[lv.key].find((c) => c.mode === level(lv.key)!.mode)?.title ?? '', clock(level(lv.key)!.until)) : L.switches.budget.expired }}</small>
            <small v-else>· {{ L.switches.budget.normal }}</small></h3>
          <div class="modes" role="radiogroup" :aria-label="lv.label">
            <button v-for="c in BUDGET_CHOICES[lv.key]" :key="c.mode" type="button" role="radio" :aria-checked="form[lv.key].mode === c.mode" :class="{ sel: form[lv.key].mode === c.mode }" @click="form[lv.key].mode = c.mode"><b>{{ c.title }}</b><small>{{ c.text }}</small></button>
          </div>
          <div v-if="form[lv.key].mode !== 'normal'" class="row">
            <label>{{ L.switches.budget.until }}<input v-model="form[lv.key].until" type="datetime-local"></label>
            <label v-if="form[lv.key].mode === 'frugal'">{{ L.switches.budget.cap(lv.key === 'week' ? 'semaine' : 'fenêtre') }}<input v-model="form[lv.key].cap" type="number" min="1" max="99" :placeholder="lv.key === 'week' ? '95' : '40'"></label>
          </div>
        </div>
        <div v-if="burn" class="row"><label>{{ L.switches.budget.pool }}<input v-model="form.maxWorkers" type="number" min="1" max="24"></label></div>
        <label class="wide">{{ L.switches.budget.note }}<textarea v-model="form.note" rows="3" maxlength="1000" /></label>
        <div class="row"><UButton :label="L.switches.budget.apply" :disabled="!can('budget-set')" :loading="busy.budget" @click="applyBudget" /></div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 22px; max-width: 920px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); } .bar p { margin: 8px 0 0; font-size: 13px; color: var(--sk-ink2); }
h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
h3 { margin: 14px 0 8px; font-size: 14px; } h3 small { font-weight: 400; color: var(--sk-ink3); }
.m { margin: 0; font-size: 13px; color: var(--sk-ink3); }
.sec { display: flex; flex-direction: column; gap: 4px; } .lead { margin: 0 0 6px; font-size: 13px; color: var(--sk-ink2); }
.field { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 12px 0; border-top: 1px solid var(--sk-line); flex-wrap: wrap; }
.fl { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 1 320px; } .fl small { font-size: 12.5px; color: var(--sk-ink3); }
.field[data-off] .fl b::after { content: " · à l'arrêt"; color: var(--sk-bad); font-weight: 500; }
.ask { color: var(--sk-warn) !important; }
.acts { display: flex; gap: 8px; }
.halt { display: flex; align-items: center; gap: 12px; padding: 10px 14px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-bad) 14%, transparent); color: var(--sk-bad); }
.halt div { display: flex; flex-direction: column; } .halt small { color: var(--sk-ink2); }
.note { padding: 9px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); font-size: 13px; }
.modes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 8px; }
.modes button { text-align: left; padding: 10px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); display: flex; flex-direction: column; gap: 4px; cursor: pointer; }
.modes button small { color: var(--sk-ink3); font-size: 12px; } .modes button.sel { border-color: var(--sk-ink); box-shadow: inset 0 0 0 1px var(--sk-ink); }
.row { display: flex; gap: 16px; align-items: flex-end; flex-wrap: wrap; margin-top: 10px; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; color: var(--sk-ink2); }
input, textarea { padding: 6px 8px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-raised); color: var(--sk-ink); font: inherit; }
.wide { margin-top: 12px; } .wide textarea { width: 100%; }
</style>
