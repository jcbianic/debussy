<script setup lang="ts">
import type { HomeFailed, HomeRead, HomeScope, HomeSource, HomeThread, HomeThreadGroup, HomeThreadView, ThreadAct, ThreadType } from "~/utils/home";

const props = withDefaults(defineProps<{ view: HomeThreadView & { groups: readonly HomeThreadGroup[] }; scope: HomeScope; types: readonly ThreadType[]; read: HomeRead; folded?: readonly string[]; notices?: readonly HomeSource[]; composing?: string; fresh?: { session: string; card: number } | null; pulls?: Readonly<Record<number, string>>; drafts?: Readonly<Record<string, string>>; busy?: boolean; failed?: HomeFailed | null; current?: string }>(), { current: "", folded: () => [], notices: () => [], composing: "", fresh: null, pulls: () => ({}), drafts: () => ({}), busy: false, failed: null });
const emit = defineEmits<{ scope: [scope: HomeScope]; type: [type: ThreadType]; types: []; fold: [key: string]; open: [thread: HomeThread]; page: [thread: HomeThread]; act: [a: ThreadAct] }>();
const { t } = useI18n();
const counted = (id: "hand" | "agent" | "queued" | "failed", word: string) => (props.view.counts[id] ? `${word} ${props.view.counts[id]}` : word);
const scopes = computed(() => [
  { id: "" as HomeScope, label: t("shell.home.threads.all") },
  { id: "hand" as HomeScope, label: counted("hand", t("shell.home.threads.hand")) },
  { id: "agent" as HomeScope, label: counted("agent", t("shell.home.threads.agent")) },
  { id: "queued" as HomeScope, label: counted("queued", t("shell.home.threads.queued")) },
  { id: "failed" as HomeScope, label: counted("failed", t("shell.home.threads.failed")) },
  { id: "closed" as HomeScope, label: t("shell.home.threads.closed") },
]);
const ICONS: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark", learning: "i-lucide-graduation-cap", request: "i-lucide-inbox", card: "i-lucide-square-kanban" };
const label = useLabel();
const typeName = (k: ThreadType) => label(THREAD_TYPE_WORDS[k]);
const shown = (k: ThreadType) => props.types.includes(k);
const verdicts = computed(() => (props.scope === "hand" ? homeVerdicts(props.view.groups) : []));
const empty = computed(() => label(THREAD_EMPTY_WORDS[props.scope]));
const above = computed(() => { let n = 0; return props.view.groups.map((g) => { const at = n; if (!props.folded.includes(g.key)) n += g.rows.length; return at; }); });   // the rows drawn above each group's
const drawn = fromTop(() => props.view.groups.reduce((n, g) => n + g.rows.length, 0), { first: 30 });   // a folded group's count: unfolded once the list is whole, they are there at once
const reached = computed(() => props.view.groups.map((g, i) => Math.min(g.rows.length, Math.max(0, drawn.value - above.value[i]!))));
</script>

<template>
  <section class="threads" :aria-label="t('shell.home.threads.title')" data-test="home-threads">
    <header class="threads__head">
      <h2>{{ t('shell.home.threads.title') }}</h2>
      <BaseSegmented :model-value="scope" :options="scopes" :label="t('shell.home.threads.label')" data-test="threads-scope" @update:model-value="(s) => emit('scope', s)" />
      <div class="threads__types" role="group" :aria-label="t('shell.home.threads.typesLabel')" data-test="threads-types">
        <button v-for="k in THREAD_TYPES" :key="k" type="button" :aria-pressed="shown(k)" :title="shown(k) ? typeName(k) : t('shell.home.threads.typeHidden', { type: typeName(k) })" :data-type="k" @click="emit('type', k)">
          <UIcon :name="ICONS[k]" class="icon-s" />{{ typeName(k) }}
        </button>
      </div>
    </header>
    <BaseNotice v-for="n in notices" :key="n" tone="bad" icon="i-lucide-circle-alert" data-test="threads-failed">{{ label(THREAD_NOTICE_WORDS[n]) }}</BaseNotice>
    <div v-if="read === 'loading'" class="threads__ghosts" aria-busy="true" :aria-label="t('shell.home.threads.reading')" data-test="threads-loading">
      <div v-for="w in [60, 44, 52]" :key="w" class="threads__ghost"><i /><i /><i :style="{ width: `${w}%` }" /></div>
    </div>
    <template v-else>
      <template v-if="view.groups.length">
        <div v-if="verdicts.length" class="threads__verdicts" data-test="threads-verdicts">
          <b>{{ t('shell.home.threads.verdicts', { n: verdicts.length }) }}</b>
          <NuxtLink v-for="th in verdicts" :key="th.key" :to="cardPath({ id: th.card! })" class="threads__verdict"><span class="num">#{{ th.card }}</span> {{ th.title }}</NuxtLink>
        </div>
        <HomeHandGroup v-for="(g, i) in view.groups" :key="g.key" :group="g" :above="above[i]" :drawn="reached[i]" :scope="scope" :folded="folded.includes(g.key)" :composing="composing" :fresh="fresh" :pulls="pulls" :busy="busy" :drafts="drafts" :failed="failed" :current="current" @fold="emit('fold', $event)" @open="emit('open', $event)" @page="emit('page', $event)" @act="emit('act', $event)" />
      </template>
      <div v-else class="threads__empty" data-test="threads-empty">
        <template v-if="view.typesOff">
          <p>{{ t('shell.home.threads.typesOff') }}</p>
          <button type="button" class="link" data-test="threads-all-types" @click="emit('types')">{{ t('shell.home.threads.showTypes') }}</button>
        </template>
        <template v-else>
          <p v-if="!notices.includes('cards')" :class="{ 'threads__said': scope === 'hand' }">{{ empty }}</p>
          <button v-if="scope !== ''" type="button" class="link" @click="emit('scope', '')">{{ t('shell.home.threads.seeAll') }}</button>
          <button v-else type="button" class="link" @click="emit('scope', 'closed')">{{ t('shell.home.threads.seeClosed') }}</button>
        </template>
      </div>
      <p v-if="view.hiddenClosed" class="threads__foot" data-test="threads-foot">
        {{ t('shell.home.threads.hidden', { n: view.hiddenClosed }) }}
        <button type="button" class="link" @click="emit('scope', 'closed')">{{ t('shell.home.threads.seeWeek') }}</button>
      </p>
    </template>
  </section>
</template>
