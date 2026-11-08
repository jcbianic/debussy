<script setup lang="ts">
// Les sessions Debussy (ADR 0013), pour le Directeur : la liste (actives ou toutes, relue toutes les 4 s), chaque propriété de chaque session
// (les principales en colonnes, toutes les autres dans la ligne dépliée), la capacité, et « Nouvelle session ». Isolé du reste de la console.
import type { DebussyList, DebussySession, DebussyTold } from "~/utils/debussy";

useHead({ title: "Sessions (Debussy)" });
const api = useDebussy();
const router = useRouter();

const all = ref(false);
const data = ref<DebussyList | null>(null);
const error = ref("");
const loading = ref(true);
const open = ref<Record<string, boolean>>({});
let seq = 0;

async function load() {
  const mine = ++seq;
  const r = await api.list(all.value);
  if (mine !== seq) return;   // une réponse plus ancienne que la dernière demande (bascule actives / toutes) est ignorée
  loading.value = false;
  if (r.ok) { data.value = { sessions: r.data?.sessions ?? [], capacity: r.data?.capacity ?? null }; error.value = ""; }
  else error.value = r.message;
}
usePoll(load, 4000);
watch(all, () => { loading.value = true; void load(); });

const sessions = computed(() => data.value?.sessions ?? []);
const target = (s: DebussySession) => (s.name && debussyLive(s) ? s.name : s.id);
const toggle = (id: string) => { open.value = { ...open.value, [id]: !open.value[id] }; };
const where = (s: DebussySession) => [s.context && `ctx ${s.context}`, s.release && `rel ${s.release}`, s.items?.length ? `items ${s.items.join(", ")}` : ""].filter(Boolean).join(" · ") || DEBUSSY_NONE;

// « Nouvelle session »
const showForm = ref(false);
const form = ref(debussyEmptyForm());
const sending = ref(false);
const told = ref<DebussyTold | null>(null);
const failure = ref("");
async function submit() {
  failure.value = ""; told.value = null;
  const b = debussyCreateBody(form.value);
  if ("error" in b) { failure.value = b.error; return; }
  sending.value = true;
  try {
    const r = await api.create(b.body);
    if (!r.ok) { failure.value = r.message; return; }
    told.value = r.data;
    const to = (b.body.name as string | undefined) ?? r.data?.session;
    void load();
    if (to) setTimeout(() => router.push(`/debussy/${encodeURIComponent(to)}`), 1200);
  } finally { sending.value = false; }
}
const FIELDS: { key: keyof ReturnType<typeof debussyEmptyForm>; label: string; hint?: string }[] = [
  { key: "name", label: "Nom", hint: "facultatif, unique parmi les sessions non terminées (ex. build-1903)" },
  { key: "cwd", label: "Dossier (cwd)" }, { key: "model", label: "Modèle" }, { key: "effort", label: "Effort" },
  { key: "budget", label: "Budget ($)" }, { key: "tools", label: "Outils" }, { key: "items", label: "Items", hint: "séparés par des virgules" },
  { key: "release", label: "Release" }, { key: "dept", label: "Département" }, { key: "context", label: "Contexte" },
  { key: "board", label: "Board" }, { key: "thread", label: "Conversation (thread)" },
];
</script>

<template>
  <div class="page">
    <header class="head">
      <div>
        <p class="eyebrow mono">Debussy · ADR 0013</p>
        <h1>Sessions</h1>
        <p v-if="data?.capacity" class="cap num"><UIcon name="i-lucide-gauge" class="size-4" /> Capacité : {{ debussyCapacityText(data.capacity) }}</p>
      </div>
      <div class="tools">
        <div class="seg" role="tablist" aria-label="Quelles sessions">
          <button type="button" role="tab" :aria-selected="!all" @click="all = false">Actives</button>
          <button type="button" role="tab" :aria-selected="all" @click="all = true">Toutes</button>
        </div>
        <UButton :icon="showForm ? 'i-lucide-x' : 'i-lucide-plus'" :label="showForm ? 'Fermer' : 'Nouvelle session'" size="sm" @click="showForm = !showForm" />
      </div>
    </header>

    <section v-if="showForm" class="new" aria-labelledby="new-t">
      <h2 id="new-t">Nouvelle session</h2>
      <form class="f" @submit.prevent="submit">
        <div class="row2">
          <UFormField label="Rôle" required><UInput v-model="form.role" class="w-full" placeholder="build, review, lecture…" /></UFormField>
          <UFormField v-for="f in FIELDS.slice(0, 1)" :key="f.key" :label="f.label" :help="f.hint"><UInput v-model="form[f.key]" class="w-full" /></UFormField>
        </div>
        <UFormField label="Prompt" required><UTextarea v-model="form.prompt" :rows="5" class="w-full" placeholder="Ce que la session doit faire" @keydown.meta.enter.prevent="submit" @keydown.ctrl.enter.prevent="submit" /></UFormField>
        <div class="grid3">
          <UFormField v-for="f in FIELDS.slice(1)" :key="f.key" :label="f.label" :help="f.hint"><UInput v-model="form[f.key]" class="w-full" size="sm" /></UFormField>
        </div>
        <UAlert v-if="failure" color="error" variant="subtle" icon="i-lucide-triangle-alert" title="Session refusée" :description="failure" />
        <UAlert v-if="told" :color="told.outcome === 'held' ? 'warning' : 'success'" variant="subtle" :icon="told.outcome === 'held' ? 'i-lucide-hourglass' : 'i-lucide-check'" :title="debussyToldText(told)" :description="`Session ${told.session ?? '?'}${told.run ? ` · run ${told.run}` : ''} : ouverture…`" />
        <div class="actions">
          <UButton type="submit" label="Lancer" icon="i-lucide-play" :loading="sending" :disabled="!form.role.trim() || !form.prompt.trim()" />
          <UButton label="Vider" color="neutral" variant="ghost" @click="form = debussyEmptyForm(); told = null; failure = ''" />
        </div>
      </form>
    </section>

    <p v-if="loading && !data" class="muted" role="status">Lecture des sessions…</p>
    <UAlert v-if="error" color="error" variant="subtle" icon="i-lucide-unplug" title="Les sessions ne sont pas lisibles" :description="error" />

    <div v-if="data" class="wrap">
      <table class="tbl">
        <thead>
          <tr>
            <th aria-label="Détails" />
            <th>Nom</th><th>Rôle</th><th>Type</th><th>État</th><th>Début</th><th class="r">Coût</th><th>Modèle</th>
            <th>Contexte / release / items</th><th>Demandeur</th><th class="r">Runs</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="s in sessions" :key="s.id">
            <tr :data-open="open[s.id] || undefined">
              <td><button type="button" class="exp" :aria-expanded="!!open[s.id]" :aria-label="`Toutes les propriétés de ${s.name ?? s.id}`" @click="toggle(s.id)"><UIcon name="i-lucide-chevron-right" class="size-4 chev" /></button></td>
              <td><NuxtLink :to="`/debussy/${encodeURIComponent(target(s))}`" class="nm mono">{{ s.name ?? s.id.slice(0, 8) }}</NuxtLink><small v-if="s.title" class="ttl">{{ s.title }}</small></td>
              <td>{{ s.role ?? DEBUSSY_NONE }}</td>
              <td class="mono sm">{{ s.kind ?? DEBUSSY_NONE }}<template v-if="s.backend"> · {{ s.backend }}</template></td>
              <td><UBadge :label="debussyStatusLabel(s.status)" :color="debussyStatusColor(s.status)" variant="subtle" /> <UBadge v-if="s.pending" :label="`${s.pending} msg`" color="info" variant="outline" size="sm" /></td>
              <td class="num sm">{{ debussyWhen(s.startedAt) }}</td>
              <td class="num r">{{ debussyCost(s.costUsd) }}<small v-if="s.budgetUsd" class="muted"> / {{ debussyCost(s.budgetUsd) }}</small></td>
              <td class="mono sm">{{ s.model ?? DEBUSSY_NONE }}</td>
              <td class="sm">{{ where(s) }}</td>
              <td class="sm">{{ debussyRequester(s.requester) }}</td>
              <td class="num r">{{ s.runsCount ?? DEBUSSY_NONE }}</td>
            </tr>
            <tr v-if="open[s.id]" class="more">
              <td />
              <td colspan="10">
                <dl class="props">
                  <div v-for="[k, v] in debussyProps(s, ['latestRun'])" :key="k"><dt class="mono">{{ k }}</dt><dd :class="{ mono: k === 'id' || k === 'cwd' }">{{ v }}</dd></div>
                </dl>
                <template v-if="s.latestRun">
                  <h3>Dernier run</h3>
                  <dl class="props">
                    <div v-for="[k, v] in debussyProps(s.latestRun)" :key="k"><dt class="mono">{{ k }}</dt><dd>{{ v }}</dd></div>
                  </dl>
                </template>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
      <p v-if="!sessions.length" class="muted empty">{{ all ? "Aucune session." : "Aucune session active (en attente, qui démarre ou en cours)." }}</p>
    </div>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 40px; display: flex; flex-direction: column; gap: 20px; }
.head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.eyebrow { margin: 0 0 6px; font-size: 12px; color: var(--sk-ink3); }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.25 var(--sk-font-display); }
h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
h3 { margin: 14px 0 8px; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink3); }
.cap { display: flex; gap: 6px; align-items: center; margin: 8px 0 0; font-size: 13px; color: var(--sk-ink2); }
.tools { display: flex; gap: 10px; align-items: center; }
.seg { display: inline-flex; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; }
.seg button { padding: 5px 12px; border: 0; background: transparent; color: var(--sk-ink2); font: inherit; font-size: 13px; cursor: pointer; }
.seg button[aria-selected="true"] { background: var(--sk-accent); color: var(--sk-on-accent); font-weight: 600; }
.new { border: 1px solid var(--sk-line); border-radius: calc(var(--sk-radius) * 1.4); padding: 16px 18px; }
.f { display: flex; flex-direction: column; gap: 14px; }
.row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.grid3 { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.actions { display: flex; gap: 8px; }
.wrap { overflow-x: auto; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
.tbl th { text-align: left; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); padding: 8px 8px; border-bottom: 1px solid var(--sk-line); white-space: nowrap; }
.tbl td { padding: 8px; border-bottom: 1px solid var(--sk-line); vertical-align: top; }
.tbl tr[data-open] td { border-bottom-color: transparent; }
.r { text-align: right; } .sm { font-size: 12px; }
.nm { color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
.ttl { display: block; color: var(--sk-ink3); font-size: 12px; max-width: 32ch; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.exp { display: grid; place-items: center; width: 24px; height: 24px; border: 0; background: none; color: var(--sk-ink3); cursor: pointer; border-radius: var(--sk-radius); }
.exp:hover { background: var(--sk-line); }
.exp[aria-expanded="true"] .chev { transform: rotate(90deg); }
.chev { transition: transform .15s; }
.more td { background: color-mix(in oklab, var(--sk-line) 30%, transparent); }
.props { margin: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 6px 18px; font-size: 12.5px; }
.props div { display: grid; grid-template-columns: 130px 1fr; gap: 8px; }
.props dt { color: var(--sk-ink3); font-size: 11.5px; } .props dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.muted { color: var(--sk-ink3); font-size: 13.5px; } .empty { padding: 12px 4px; }
@media (max-width: 800px) { .row2 { grid-template-columns: 1fr; } }
</style>
