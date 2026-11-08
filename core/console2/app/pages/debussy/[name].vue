<script setup lang="ts">
// Une session Debussy (ADR 0013, `get`), pour le Directeur : toutes ses propriétés, ses runs, ses messages (en attente, délivrés), les
// dernières étapes de son transcript (relues toutes les 3 s tant qu'elle vit), un message à lui dire (`tell`) et l'arrêt (`stop`, confirmé).
import type { DebussyDetail, DebussyTold } from "~/utils/debussy";

const route = useRoute();
const api = useDebussy();
const name = computed(() => String(route.params.name));
useHead({ title: computed(() => `${name.value} · Sessions (Debussy)`) });

const detail = ref<DebussyDetail | null>(null);
const status = ref<"loading" | "ok" | "missing" | "error">("loading");
const error = ref("");
let seq = 0;

async function load(force = false) {
  // Une session finie ne change plus : on ne la relit qu'après un geste (message, arrêt) ou à l'arrivée sur la page.
  if (!force && detail.value && !debussyLive(detail.value.session)) return;
  const mine = ++seq;
  const r = await api.get(name.value, 60);
  if (mine !== seq) return;
  if (r.ok) {
    detail.value = { session: r.data.session, runs: r.data.runs ?? [], messages: r.data.messages ?? [], steps: r.data.steps ?? [] };
    status.value = "ok"; error.value = "";
  } else if (r.status === 404 && !detail.value) { status.value = "missing"; error.value = r.message; }
  else if (!detail.value) { status.value = "error"; error.value = r.message; }
  else error.value = r.message;   // une relecture qui échoue garde ce qui est affiché
}
usePoll(() => load(), 3000);
watch(name, () => { detail.value = null; status.value = "loading"; void load(true); });

const s = computed(() => detail.value?.session ?? null);
const live = computed(() => debussyLive(s.value));
const pending = computed(() => (detail.value?.messages ?? []).filter((m) => m.state === "pending"));
const delivered = computed(() => (detail.value?.messages ?? []).filter((m) => m.state !== "pending"));
const closedStates = new Set(["done", "failed", "stopped", "lost"]);
const canStop = computed(() => !!s.value && !s.value.closed && !(closedStates.has(String(s.value.status)) && !s.value.running));
const safeUrl = computed(() => (s.value?.cloudUrl && /^https:\/\//.test(s.value.cloudUrl) ? s.value.cloudUrl : undefined));
const STEP_ICON: Record<string, string> = { prompt: "i-lucide-message-square-text", say: "i-lucide-bot", text: "i-lucide-bot", assistant: "i-lucide-bot", user: "i-lucide-user", tool: "i-lucide-wrench", tool_use: "i-lucide-wrench", result: "i-lucide-corner-down-right", tool_result: "i-lucide-corner-down-right", error: "i-lucide-triangle-alert" };
const clockOf = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");

// Le message
const text = ref("");
const sending = ref(false);
const told = ref<DebussyTold | null>(null);
const failure = ref("");
async function send() {
  const t = text.value.trim();
  if (!t || sending.value) return;
  sending.value = true; failure.value = ""; told.value = null;
  try {
    const r = await api.tell(s.value?.id ?? name.value, t);
    if (r.ok) { told.value = r.data; text.value = ""; await load(true); }
    else failure.value = r.message;
  } finally { sending.value = false; }
}

// L'arrêt
const stopOpen = ref(false);
const stopReason = ref("");
const stopping = ref(false);
const stopFailure = ref("");
async function stop() {
  stopping.value = true; stopFailure.value = "";
  try {
    const r = await api.stop(s.value?.id ?? name.value, stopReason.value);
    if (r.ok) {
      stopOpen.value = false; stopReason.value = "";
      if (r.data?.session && detail.value) detail.value = { ...detail.value, session: r.data.session };
      await load(true);
    } else stopFailure.value = r.message;
  } finally { stopping.value = false; }
}
</script>

<template>
  <div v-if="status === 'loading'" class="page" role="status"><p class="muted">Lecture de la session…</p></div>
  <div v-else-if="status === 'missing'" class="page">
    <h1>Session introuvable</h1>
    <p class="muted">Aucune session Debussy <span class="mono">{{ name }}</span> ({{ error }}). <NuxtLink to="/debussy">Retour aux sessions</NuxtLink></p>
  </div>
  <div v-else-if="status === 'error' || !s || !detail" class="page" role="alert">
    <h1>La session n'est pas lisible</h1>
    <p class="muted">{{ error }} · <NuxtLink to="/debussy">Retour aux sessions</NuxtLink></p>
  </div>
  <div v-else class="page">
    <header class="head">
      <div>
        <p class="eyebrow mono"><NuxtLink to="/debussy">Sessions (Debussy)</NuxtLink> · {{ s.id }}</p>
        <h1>{{ s.name ?? s.id }} <UBadge :label="debussyStatusLabel(s.status)" :color="debussyStatusColor(s.status)" variant="subtle" /></h1>
        <p v-if="s.title" class="sub">{{ s.title }}</p>
        <p class="sub num">{{ s.role ?? "?" }} · {{ s.kind ?? "?" }}<template v-if="s.backend"> · {{ s.backend }}</template> · {{ debussyCost(s.costUsd) }}<template v-if="s.budgetUsd"> / {{ debussyCost(s.budgetUsd) }}</template> · {{ s.runsCount ?? detail.runs.length }} run(s)<template v-if="safeUrl"> · <a :href="safeUrl" target="_blank" rel="noopener noreferrer">cloud</a></template></p>
      </div>
      <div class="tools">
        <UBadge v-if="live" label="relu toutes les 3 s" color="neutral" variant="outline" icon="i-lucide-radio-tower" />
        <UButton v-if="canStop" label="Arrêter" icon="i-lucide-square" color="error" variant="outline" size="sm" @click="stopOpen = true" />
      </div>
    </header>
    <UAlert v-if="error" color="warning" variant="subtle" icon="i-lucide-unplug" title="Dernière relecture en échec" :description="error" />

    <div class="grid">
      <div class="col">
        <section aria-labelledby="msg-t">
          <h2 id="msg-t">Lui écrire</h2>
          <form class="say" @submit.prevent="send">
            <UTextarea v-model="text" :rows="3" class="w-full" placeholder="Votre message à la session (reprise, file d'attente ou attente : le cœur décide)" :disabled="sending" @keydown.meta.enter.prevent="send" @keydown.ctrl.enter.prevent="send" />
            <div class="actions">
              <UButton type="submit" label="Envoyer" icon="i-lucide-send" :loading="sending" :disabled="!text.trim()"><template #trailing><UKbd value="meta" /><UKbd value="enter" /></template></UButton>
            </div>
          </form>
          <UAlert v-if="told" class="mt" :color="told.outcome === 'held' ? 'warning' : 'success'" variant="subtle" :icon="told.outcome === 'held' ? 'i-lucide-hourglass' : 'i-lucide-check'" :title="debussyToldText(told)" />
          <UAlert v-if="failure" class="mt" color="error" variant="subtle" icon="i-lucide-triangle-alert" title="Message refusé" :description="failure" />
        </section>

        <section aria-labelledby="pend-t">
          <h2 id="pend-t">Messages ({{ pending.length }} en attente, {{ delivered.length }} délivré(s))</h2>
          <ol v-if="detail.messages.length" class="msgs">
            <li v-for="m in [...pending, ...delivered]" :key="m.id" :data-state="m.state">
              <div class="mh">
                <UBadge :label="m.state === 'pending' ? 'en attente' : 'délivré'" :color="m.state === 'pending' ? 'warning' : 'neutral'" variant="subtle" size="sm" />
                <b>{{ m.sender ?? "?" }}</b>
                <span class="num when">{{ debussyWhen(m.at) }}</span>
                <span v-if="m.awaited" class="muted sm">réponse attendue</span>
                <span v-if="m.deliveredAt" class="muted sm">délivré {{ debussyWhen(m.deliveredAt) }}</span>
                <span v-if="m.run" class="mono sm muted">run {{ m.run }}</span>
              </div>
              <p class="body">{{ m.body }}</p>
            </li>
          </ol>
          <p v-else class="muted">Aucun message.</p>
        </section>

        <section aria-labelledby="steps-t">
          <h2 id="steps-t">Transcript (dernières étapes)</h2>
          <ol v-if="detail.steps.length" class="steps">
            <li v-for="(st, i) in detail.steps" :key="i" :data-kind="st.kind">
              <UIcon :name="STEP_ICON[st.kind] ?? 'i-lucide-dot'" class="size-4 ic" :aria-label="st.kind" />
              <span class="num when">{{ clockOf(st.at) }}</span>
              <span class="txt" :class="{ mono: /tool|result|error/.test(st.kind) }"><b v-if="st.tool" class="mono">{{ st.tool }} </b>{{ st.text }}</span>
            </li>
          </ol>
          <p v-else class="muted">Aucune étape lisible.</p>
        </section>

        <section aria-labelledby="runs-t">
          <h2 id="runs-t">Runs ({{ detail.runs.length }})</h2>
          <div class="wrap">
            <table v-if="detail.runs.length" class="tbl">
              <thead><tr><th>n°</th><th>État</th><th>Début</th><th>Fin</th><th class="r">Coût</th><th class="r">Tours</th><th>Contexte</th><th>Modèle</th><th>Sortie</th><th>Demandé par</th></tr></thead>
              <tbody>
                <template v-for="r in detail.runs" :key="r.id">
                  <tr>
                    <td class="num">{{ r.n }}</td>
                    <td><UBadge :label="debussyStatusLabel(r.status)" :color="debussyStatusColor(r.status)" variant="subtle" size="sm" /><UBadge v-if="r.budgetExceeded" label="budget dépassé" color="error" variant="outline" size="sm" /><UBadge v-else-if="r.budgetAlert" label="alerte budget" color="warning" variant="outline" size="sm" /></td>
                    <td class="num sm">{{ debussyWhen(r.startedAt) }}</td>
                    <td class="num sm">{{ debussyWhen(r.endedAt) }}</td>
                    <td class="num r">{{ debussyCost(r.costUsd) }}</td>
                    <td class="num r">{{ r.turns ?? DEBUSSY_NONE }}</td>
                    <td class="num sm">{{ debussyContextUse(r) }}</td>
                    <td class="mono sm">{{ r.modelId ?? DEBUSSY_NONE }}</td>
                    <td class="sm">{{ r.exitCode ?? DEBUSSY_NONE }}<template v-if="r.lostCause"> · {{ r.lostCause }}</template></td>
                    <td class="sm">{{ debussyRequester(r.requestedBy) }}</td>
                  </tr>
                  <tr class="more"><td colspan="10">
                    <details><summary>Toutes les propriétés du run {{ r.n }}</summary>
                      <dl class="props"><div v-for="[k, v] in debussyProps(r)" :key="k"><dt class="mono">{{ k }}</dt><dd>{{ v }}</dd></div></dl>
                    </details>
                  </td></tr>
                </template>
              </tbody>
            </table>
            <p v-else class="muted">Aucun run (une session en attente n'en a pas encore).</p>
          </div>
        </section>
      </div>

      <aside class="meta" aria-label="Toutes les propriétés de la session">
        <h2>Propriétés</h2>
        <dl>
          <div v-for="[k, v] in debussyProps(s, ['latestRun'])" :key="k"><dt class="mono">{{ k }}</dt><dd :class="{ mono: k === 'id' || k === 'cwd' || k === 'branch' }">{{ v }}</dd></div>
        </dl>
        <template v-if="s.latestRun">
          <h2 class="mt2">Dernier run</h2>
          <dl><div v-for="[k, v] in debussyProps(s.latestRun)" :key="k"><dt class="mono">{{ k }}</dt><dd>{{ v }}</dd></div></dl>
        </template>
      </aside>
    </div>

    <UModal v-model:open="stopOpen" :title="`Arrêter ${s.name ?? s.id} ?`" description="Le run en cours est arrêté et la session close. Ce geste ne se défait pas.">
      <template #body>
        <UFormField label="Raison (facultative)"><UInput v-model="stopReason" class="w-full" placeholder="Ex. : fausse piste" @keydown.enter.prevent="stop" /></UFormField>
        <UAlert v-if="stopFailure" class="mt" color="error" variant="subtle" icon="i-lucide-triangle-alert" title="Arrêt refusé" :description="stopFailure" />
      </template>
      <template #footer>
        <UButton label="Arrêter la session" icon="i-lucide-square" color="error" :loading="stopping" @click="stop" />
        <UButton label="Annuler" color="neutral" variant="ghost" @click="stopOpen = false" />
      </template>
    </UModal>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 40px; display: flex; flex-direction: column; gap: 20px; }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.eyebrow { margin: 0 0 6px; font-size: 12px; color: var(--sk-ink3); }
.eyebrow a, .muted a, .sub a { color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.25 var(--sk-font-display); display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.sub { margin: 6px 0 0; font-size: 13px; color: var(--sk-ink2); }
h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.tools { display: flex; gap: 8px; align-items: center; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 40px; align-items: start; }
.col { display: flex; flex-direction: column; gap: 28px; min-width: 0; }
.say { display: flex; flex-direction: column; gap: 8px; } .actions { display: flex; gap: 8px; }
.mt { margin-top: 10px; } .mt2 { margin-top: 20px; }
.msgs { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.msgs li { padding: 10px 4px; border-bottom: 1px solid var(--sk-line); }
.msgs li[data-state="pending"] { background: color-mix(in oklab, var(--sk-warn) 6%, transparent); }
.mh { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.body { margin: 6px 0 0; font-size: 13.5px; white-space: pre-wrap; overflow-wrap: anywhere; }
.steps { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.steps li { display: grid; grid-template-columns: 20px 70px minmax(0, 1fr); gap: 10px; align-items: baseline; padding: 7px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13px; }
.steps li[data-kind="error"] { color: var(--sk-bad); }
.steps .txt { overflow-wrap: anywhere; white-space: pre-wrap; } .steps .mono { font-size: 12px; }
.ic { color: var(--sk-ink3); position: relative; top: 3px; }
.when { font-size: 12px; color: var(--sk-ink3); }
.wrap { overflow-x: auto; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
.tbl th { text-align: left; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); padding: 8px; border-bottom: 1px solid var(--sk-line); white-space: nowrap; }
.tbl td { padding: 8px; border-bottom: 1px solid var(--sk-line); vertical-align: top; }
.tbl tr:not(.more) td { border-bottom-color: transparent; }
.more td { padding-top: 0; } .more summary { cursor: pointer; font-size: 12px; color: var(--sk-ink3); }
.r { text-align: right; } .sm { font-size: 12px; }
.props { margin: 8px 0 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 6px 18px; font-size: 12.5px; }
.props div { display: grid; grid-template-columns: 120px 1fr; gap: 8px; }
.props dt { color: var(--sk-ink3); font-size: 11.5px; } .props dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.meta dl { margin: 0; display: grid; gap: 7px; font-size: 12.5px; }
.meta dl div { display: grid; grid-template-columns: 120px 1fr; gap: 8px; }
.meta dt { color: var(--sk-ink3); font-size: 11.5px; } .meta dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.muted { color: var(--sk-ink3); font-size: 13.5px; }
@media (max-width: 1000px) { .grid { grid-template-columns: 1fr; gap: 24px; } .steps li { grid-template-columns: 20px 1fr; } .steps li .when { display: none; } }
</style>
