<script setup lang="ts">
// Supervision (SUP-12) : les task-masters et leurs cartes, le Board Master (son rapport, ce qu'il te dit, son fil), ce que la supervision a
// coûté aujourd'hui contre ses plafonds, les questions de côté, et le compositeur. Lecture de GET /api/supervision (le bandeau de
// l'en-tête la relit toutes les 30 s) ; rien n'est simulé : sans cœur, la page le dit.
useHead({ title: "Supervision · Panneau de contrôle" });
const route = useRoute();
const toast = useToast();
const { view, error, now, live, sending, read, send } = useSupervision({ poll: false });
onMounted(read);
const active = computed(() => (view.value?.instances ?? []).filter((i) => !i.retiredAt));
const retired = computed(() => (view.value?.instances ?? []).filter((i) => i.retiredAt));
const bm = computed(() => view.value?.boardMaster);
const bmInbox = computed(() => (bm.value?.threads ?? []).filter((m) => m.state !== "reply"));
const initialTo = computed(() => (typeof route.query.to === "string" ? route.query.to : undefined));
const MODE = { off: "réveils coupés", dry: "réveils à blanc", on: "réveils actifs" } as const;

async function onSend(to: string, text: string, done: (ok: boolean, message: string) => void) {
  const r = await send(to, text);
  if (r.ok) {
    toast.add({ title: `Déposé pour ${to === "boardmaster" ? "le Board Master" : to}`, description: "Il le lira à son prochain réveil.", color: "success", icon: "i-lucide-inbox" });
    done(true, "");
  } else done(false, r.error.message);
}
</script>

<template>
  <ComingSoon v-if="!live" title="Supervision" text="La supervision des cartes orchestrées se lit au cœur : cette console n'en a pas (données simulées)." />
  <p v-else-if="error && !view" class="err" role="alert">{{ error }}</p>
  <p v-else-if="!view" class="muted">Lecture…</p>
  <div v-else class="sup">
    <section class="head">
      <p class="mode" :data-mode="view.mode"><UIcon name="i-lucide-alarm-clock" class="size-4" />{{ MODE[view.mode] }}<span v-if="view.paused" class="paused"> · tenue par {{ view.paused }}</span></p>
      <ul class="costs" aria-label="Dépense du jour">
        <li v-for="c in view.costs" :key="c.family" :data-over="costLine(c).over || undefined">
          <span class="lbl">{{ costLine(c).label }}</span>
          <span class="bar"><span :style="{ width: `${costLine(c).pct}%` }" /></span>
          <span class="num">{{ costLine(c).text }}</span>
        </li>
      </ul>
      <p class="read">Lu {{ agoOf(view.at, now) }}</p>
    </section>

    <h2 class="sec">Task-masters</h2>
    <div v-if="active.length" class="grid">
      <ControlSupervisionInstance v-for="i in active" :key="i.id" :instance="i" :now="now" />
    </div>
    <p v-else class="muted">Aucun task-master : le premier naît quand une carte orchestrée reçoit son Go.</p>

    <h2 class="sec">Board Master</h2>
    <section v-if="bm" class="bm" :data-state="bm.state" aria-label="Board Master">
      <header>
        <h3><UIcon name="i-lucide-crown" class="size-4" />Board Master</h3>
        <span class="badge" :data-state="bm.state">{{ bmStateLabel(bm.state) }}</span>
        <span v-if="bm.failures" class="meta">{{ bm.failures }} échec{{ bm.failures > 1 ? "s" : "" }} de suite</span>
      </header>
      <p v-if="bmNote(bm)" class="muted" data-testid="bm-note">{{ bmNote(bm) }}</p>
      <div class="report">
        <h4>Rapport</h4>
        <p v-if="bm.report" class="txt">{{ bm.report.text }} <span class="when">{{ agoOf(bm.report.at, now) }}</span></p>
        <p v-else class="muted">Aucun rapport.</p>
      </div>
      <div class="report">
        <h4>Ce qu'il te dit</h4>
        <ul v-if="bm.tellDirector.length" class="told">
          <li v-for="t in bm.tellDirector" :key="t.at">{{ t.text }} <span class="when">{{ agoOf(t.at, now) }}</span></li>
        </ul>
        <p v-else class="muted">Rien pour l'instant.</p>
      </div>
      <details v-if="bm.memo" class="memo"><summary>Mémo · {{ agoOf(bm.memo.at, now) }}</summary><p>{{ bm.memo.text }}</p></details>
      <!-- Ses réponses sont « Ce qu'il te dit » (son outbox) : le fil ne garde que ce qu'il a reçu. -->
      <ControlSupervisionThread v-if="bmInbox.length" :messages="bmInbox" :now="now" />
    </section>

    <ControlSupervisionComposer :view="view" :sending="sending" :initial-to="initialTo" @send="onSend" />

    <template v-if="view.asides.length">
      <h2 class="sec">Questions de côté</h2>
      <ul class="asides">
        <li v-for="(a, k) in view.asides" :key="`${a.at}-${k}`">
          <p class="who"><b>{{ a.by }}</b> sur <NuxtLink :to="`/board/tasks/${a.card}`">{{ a.card }}</NuxtLink> · {{ agoOf(a.at, now) }}<template v-if="a.costUsd !== undefined"> · {{ a.costUsd.toFixed(2).replace(".", ",") }} $</template></p>
          <p class="q">{{ a.q }}</p>
          <p class="a">{{ a.a }}</p>
        </li>
      </ul>
    </template>

    <details v-if="retired.length" class="retired">
      <summary>{{ retired.length }} task-master{{ retired.length > 1 ? "s" : "" }} retiré{{ retired.length > 1 ? "s" : "" }}</summary>
      <div class="grid">
        <ControlSupervisionInstance v-for="i in retired" :key="i.id" :instance="i" :now="now" />
      </div>
    </details>
  </div>
</template>

<style scoped>
.sup { display: flex; flex-direction: column; gap: 14px; }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; }
.mode { display: inline-flex; align-items: center; gap: 6px; margin: 0; padding: 3px 10px; border-radius: 99px; background: var(--sk-sunk); font: 600 12px var(--sk-font-ui); color: var(--sk-ink2); }
.mode[data-mode="on"] { color: var(--sk-ok); }
.paused { font-weight: 500; }
.costs { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px 18px; flex: 1 1 320px; }
.costs li { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: var(--sk-ink2); }
.bar { width: 80px; height: 6px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; }
.bar span { display: block; height: 100%; background: var(--sk-accent); }
.costs li[data-over] .bar span { background: var(--sk-bad); }
.num { font-family: var(--sk-font-mono); font-size: 12px; color: var(--sk-ink); }
.read { margin: 0 0 0 auto; font-size: 12px; color: var(--sk-ink3); }
.sec { margin: 6px 0 0; font: 600 12px/1.2 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); gap: 12px; align-items: start; }
.bm { padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); display: flex; flex-direction: column; gap: 10px; }
.bm[data-state="down"] { border-color: var(--sk-bad); }
.bm header { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 10px; }
h3 { display: inline-flex; align-items: center; gap: 6px; margin: 0; font: 600 14px var(--sk-font-ui); }
h4 { margin: 0 0 4px; font: 600 11.5px var(--sk-font-ui); color: var(--sk-ink3); }
.badge { padding: 1px 8px; border-radius: 99px; background: var(--sk-sunk); font: 600 11px var(--sk-font-ui); color: var(--sk-ink2); }
.badge[data-state="down"] { background: color-mix(in oklab, var(--sk-bad) 16%, transparent); color: var(--sk-bad); }
.badge[data-state="running"] { color: var(--sk-ok); }
.badge[data-state="off"], .badge[data-state="absent"] { color: var(--sk-ink3); }
.meta { margin-left: auto; font-size: 12px; color: var(--sk-ink3); }
.txt { margin: 0; font-size: 13px; white-space: pre-wrap; overflow-wrap: anywhere; }
.when { font-size: 11.5px; color: var(--sk-ink3); white-space: nowrap; }
.told { margin: 0; padding-left: 18px; font-size: 13px; display: flex; flex-direction: column; gap: 4px; overflow-wrap: anywhere; }
.memo summary { cursor: pointer; font-size: 12.5px; color: var(--sk-ink2); }
.memo p { margin: 6px 0 0; font-size: 12.5px; white-space: pre-wrap; }
.asides { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.asides li { padding: 8px 12px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.asides .who { margin: 0; font-size: 11.5px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.asides .who a { color: var(--sk-accent); text-decoration: none; font-family: var(--sk-font-mono); }
.asides .q { margin: 4px 0 0; font-size: 13px; font-weight: 600; }
.asides .a { margin: 2px 0 0; font-size: 13px; color: var(--sk-ink2); white-space: pre-wrap; overflow-wrap: anywhere; }
.retired summary { cursor: pointer; font-size: 12.5px; color: var(--sk-ink2); margin-bottom: 10px; }
.muted { margin: 0; color: var(--sk-ink3); font-size: 12.5px; }
.err { margin: 0; color: var(--sk-bad); font-size: 13px; }
</style>
