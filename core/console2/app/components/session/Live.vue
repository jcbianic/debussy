<script setup lang="ts">
// Une session du cœur, en lecture seule (ADR 0007) : profil, rôle, état, durées, code de sortie, usage, événements liés, carte, et son fil
// (écart local n° 2 : les dernières étapes de son transcript, relues toutes les 5 s tant qu'elle tourne). Ni pause, ni arrêt, ni message.
const route = useRoute();
const { card, gw } = useConsole();
const id = computed(() => String(route.params.id));
const { detail: s, status, error } = useSessionDetail(id);
const { thread, status: threadStatus, error: threadError } = useSessionThread(id);
const nowMs = useState("now", () => Date.now());
const c = computed(() => (s.value ? card(s.value.task) : undefined));
useHead({ title: computed(() => `${id.value} · Debussy`) });
const when = (iso: string | undefined) => (iso ? new Date(iso).toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");
const dur = computed(() => (s.value ? sessionMinutes(s.value, nowMs.value) : undefined));
const EVENT_ICON = { started: "i-lucide-play", adopted: "i-lucide-rotate-ccw", finished: "i-lucide-flag", usage: "i-lucide-coins", error: "i-lucide-triangle-alert" } as const;
const STEP_ICON = { prompt: "i-lucide-message-square-text", say: "i-lucide-bot", tool: "i-lucide-wrench", result: "i-lucide-corner-down-right", error: "i-lucide-triangle-alert" } as const;
const clock = (iso: string | undefined) => (iso ? new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");
const safeUrl = computed(() => (s.value?.url && /^https:\/\//.test(s.value.url) ? s.value.url : undefined));
</script>

<template>
  <div v-if="status === 'loading'" class="page" role="status"><p class="muted">Lecture de la session…</p></div>
  <div v-else-if="status === 'missing'" class="page">
    <h1>Session introuvable</h1>
    <p class="muted">Le journal du cœur ne contient aucune session <span class="mono">{{ id }}</span>. <NuxtLink to="/control">Retour au panneau de contrôle</NuxtLink></p>
  </div>
  <div v-else-if="status === 'error' || !s" class="page" role="alert">
    <h1>La session n'est pas lisible</h1>
    <p class="muted">{{ error }}</p>
  </div>
  <div v-else class="page">
    <header class="head">
      <p class="eyebrow mono">{{ s.id }} · profil {{ s.profile }}</p>
      <h1>{{ ROLE_LABEL[s.role] }} <span class="on">sur</span>{{ " " }}<NuxtLink v-if="c" :to="`/board/tasks/${c.task}`">{{ c.title }} <span class="mono tid">{{ c.task }}</span></NuxtLink>
        <span v-else class="mono">{{ s.task }}</span>
      </h1>
    </header>

    <div class="grid">
      <section aria-labelledby="ev">
        <h2 id="ev">Événements liés</h2>
        <ol class="events">
          <li v-for="(e, i) in s.events" :key="i" :data-kind="e.kind">
            <UIcon :name="EVENT_ICON[e.kind]" class="size-4 ic" />
            <span class="num when">{{ when(e.at) }}</span>
            <span>{{ e.text }}</span>
          </li>
        </ol>
        <p v-if="!s.events.length" class="muted">Le journal ne porte aucun événement pour cette session.</p>

        <section class="thread" aria-labelledby="fil" :aria-busy="threadStatus === 'loading'">
          <h2 id="fil">{{ L.sessionThread.title }}</h2>
          <p v-if="threadStatus === 'loading'" class="muted" role="status">{{ L.sessionThread.loading }}</p>
          <p v-else-if="threadStatus === 'missing'" class="muted">{{ L.sessionThread.empty }}</p>
          <p v-else-if="threadStatus === 'error' || !thread" class="muted" role="alert">{{ L.sessionThread.failed(threadError ?? "") }}</p>
          <template v-else>
            <p v-if="threadError" class="muted" role="alert">{{ L.sessionThread.failed(threadError) }}</p>
            <ol v-if="thread.steps.length" class="steps">
              <li v-for="(st, i) in thread.steps" :key="i" :data-kind="st.kind">
                <UIcon :name="STEP_ICON[st.kind]" class="size-4 ic" :aria-label="L.sessionThread.kind[st.kind]" />
                <span class="num when">{{ clock(st.at) }}</span>
                <span class="txt" :class="{ mono: st.kind === 'tool' || st.kind === 'result' || st.kind === 'error' }">{{ st.text }}</span>
              </li>
            </ol>
            <p v-else class="muted">{{ L.sessionThread.empty }}</p>
            <p class="note"><UIcon :name="thread.live ? 'i-lucide-radio-tower' : 'i-lucide-scroll-text'" class="size-4" />
              {{ thread.live ? L.sessionThread.live : L.sessionThread.ended(thread.steps.length) }} {{ L.sessionThread.readOnly }}</p>
          </template>
        </section>
      </section>

      <aside class="meta" aria-label="Détails de la session">
        <dl>
          <div><dt>État</dt><dd><UBadge :label="STATE_LABEL[s.state]" :color="STATE_COLOR[s.state]" variant="subtle" /> <UBadge v-if="s.adopted" label="reprise" color="info" variant="subtle" /></dd></div>
          <div><dt>Rôle</dt><dd>{{ ROLE_LABEL[s.role] }}</dd></div>
          <div><dt>Profil</dt><dd class="mono">{{ s.profile }}</dd></div>
          <div><dt>Lieu</dt><dd>{{ s.where === "cloud" ? "cloud" : "local" }}</dd></div>
          <div><dt>Début</dt><dd class="num">{{ when(s.startedAt) }}</dd></div>
          <div v-if="s.finishedAt"><dt>Fin</dt><dd class="num">{{ when(s.finishedAt) }}</dd></div>
          <div v-if="dur !== undefined"><dt>Durée</dt><dd class="num">{{ fmtDuration(dur) }}<template v-if="s.state === 'running'"> (en cours)</template></dd></div>
          <div v-if="s.exitCode !== undefined"><dt>Code de sortie</dt><dd class="num mono">{{ s.exitCode === null ? "aucun (interrompue)" : s.exitCode }}</dd></div>
          <div v-if="s.stepAtStart"><dt>Étape à l'ouverture</dt><dd>{{ stepLabel(s.stepAtStart) }}</dd></div>
          <div v-if="s.slot"><dt>Emplacement</dt><dd>{{ s.slot === "reserved" ? "réservé" : "partagé" }}</dd></div>
          <template v-if="s.usage">
            <div><dt>Tokens</dt><dd class="num">{{ fmtTokens(s.usage.in) }} entrants · {{ fmtTokens(s.usage.out) }} sortants<template v-if="s.usage.cacheRead + s.usage.cacheWrite"> · {{ fmtTokens(s.usage.cacheRead + s.usage.cacheWrite) }} cache</template></dd></div>
            <div><dt>Coût d'usage</dt><dd class="num">{{ fmtCost(s.usage.costUsd) }}</dd></div>
            <div v-if="s.usage.turns !== undefined"><dt>Tours</dt><dd class="num">{{ s.usage.turns }}</dd></div>
          </template>
          <div v-else-if="s.state !== 'running'"><dt>Usage</dt><dd class="muted">non mesuré</dd></div>
          <div v-if="s.claudeSessionId"><dt>Côté claude</dt><dd class="mono small">{{ s.claudeSessionId }}</dd></div>
          <div v-if="safeUrl"><dt>Lien</dt><dd><a :href="safeUrl" target="_blank" rel="noopener noreferrer">{{ safeUrl }}</a></dd></div>
          <div v-if="s.error"><dt>Erreur</dt><dd class="err">{{ s.error }}</dd></div>
        </dl>
        <SessionRelocate :session="s" />
        <UButton v-if="c" :to="`/board/tasks/${c.task}`" icon="i-lucide-arrow-right" trailing size="sm" color="neutral" variant="outline" label="Ouvrir la carte" />
      </aside>
    </div>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 40px; display: flex; flex-direction: column; gap: 20px; }
.eyebrow { margin: 0 0 6px; font-size: 12px; color: var(--sk-ink3); }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.25 var(--sk-font-display); text-wrap: balance; max-width: 64ch; }
h1 a, .muted a { color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
.on { font-weight: 400; color: var(--sk-ink3); }
.tid { font-size: 13px; color: var(--sk-ink3); }
h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.grid { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 40px; align-items: start; }
.events { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.events li { display: grid; grid-template-columns: 20px 150px minmax(0, 1fr); gap: 10px; align-items: baseline; padding: 10px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13.5px; }
.events li[data-kind="error"] { color: var(--sk-bad); } .ic { color: var(--sk-ink3); position: relative; top: 3px; }
.thread { margin-top: 28px; }
.steps { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.steps li { display: grid; grid-template-columns: 20px 70px minmax(0, 1fr); gap: 10px; align-items: baseline; padding: 7px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13px; }
.steps li[data-kind="error"] { color: var(--sk-bad); } .steps li[data-kind="result"] { color: var(--sk-ink2); }
.steps .txt { overflow-wrap: anywhere; white-space: pre-wrap; } .steps .mono { font-size: 12px; }
.when { font-size: 12px; color: var(--sk-ink3); }
.meta dl { margin: 0 0 16px; display: grid; gap: 10px; font-size: 13px; }
.meta dl div { display: grid; grid-template-columns: 110px 1fr; gap: 8px; }
.meta dt { color: var(--sk-ink3); } .meta dd { margin: 0; word-break: break-word; }
.small { font-size: 11.5px; } .err { color: var(--sk-bad); }
.note { display: flex; gap: 8px; align-items: flex-start; margin: 18px 0 0; font-size: 12.5px; color: var(--sk-ink3); line-height: 1.5; max-width: 70ch; }
.muted { color: var(--sk-ink3); font-size: 13.5px; }
@media (max-width: 1000px) { .grid { grid-template-columns: 1fr; gap: 24px; } .events li, .steps li { grid-template-columns: 20px 1fr; } .events li .when, .steps li .when { display: none; } }
</style>
