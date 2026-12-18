<script setup lang="ts">
// « Fils »: the conversations held off the boards, the learnings and the requests of the post boards, as the Home orders them (`homeThreadView`: yours first, then what failed, what works, what waits, what rests, what
// is closed). A segmented filter by state (the band's counters are its shortcuts) and a toggle per type; the foot counts the threads closed for more than 24 h, which
// « Clos » shows over 7 days. A source that failed says so, one notice each, and the others are shown as usual: a missing line is never taken for « nothing ». The gestures of a row (`ThreadAct`) go up as they are. Presenter: the view, the scope, the types kept, the notices, the composer asked and the pull requests read come from the Home.
import type { HomeHandGroup as HandGroupData, HomeRead, HomeScope, HomeSource, HomeThread, HomeThreadView, ThreadAct, ThreadType } from "~/utils/home";

const props = withDefaults(defineProps<{ view: HomeThreadView; scope: HomeScope; types: readonly ThreadType[]; read: HomeRead; hand?: readonly HandGroupData[] | null; folded?: readonly string[]; notices?: readonly HomeSource[]; composing?: string; fresh?: { session: string; card: number } | null; pulls?: Readonly<Record<number, string>>; busy?: boolean; failure?: string }>(), { hand: null, folded: () => [], notices: () => [], composing: "", fresh: null, pulls: () => ({}), busy: false, failure: "" });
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
const empty = computed(() => label(THREAD_EMPTY_WORDS[props.scope]));
</script>

<template>
  <section class="threads" :aria-label="t('shell.home.threads.title')" data-test="home-threads">
    <header class="threads__head">
      <h2>{{ t('shell.home.threads.title') }}<small v-if="scope === 'hand'">{{ t('shell.home.threads.scopeHand') }}</small><small v-else>{{ t('shell.home.threads.scope') }}</small></h2>
      <BaseSegmented :model-value="scope" :options="scopes" :label="t('shell.home.threads.label')" data-test="threads-scope" @update:model-value="(s) => emit('scope', s)" />
      <div class="threads__types" role="group" :aria-label="t('shell.home.threads.typesLabel')" data-test="threads-types">
        <button v-for="k in THREAD_TYPES" :key="k" type="button" :aria-pressed="shown(k)" :title="shown(k) ? typeName(k) : t('shell.home.threads.typeHidden', { type: typeName(k) })" :aria-label="typeName(k)" :data-type="k" @click="emit('type', k)">
          <UIcon :name="ICONS[k]" class="icon-s" />
        </button>
      </div>
    </header>
    <BaseNotice v-for="n in notices" :key="n" tone="bad" icon="i-lucide-circle-alert" data-test="threads-failed">{{ label(THREAD_NOTICE_WORDS[n]) }}</BaseNotice>
    <div v-if="read === 'loading'" class="threads__ghosts" aria-busy="true" :aria-label="t('shell.home.threads.reading')" data-test="threads-loading">
      <div v-for="w in [60, 44, 52]" :key="w" class="threads__ghost"><i /><i /><i :style="{ width: `${w}%` }" /></div>
    </div>
    <template v-else>
      <template v-if="hand?.length">
        <HomeHandGroup v-for="g in hand" :key="g.key" :group="g" :folded="folded.includes(g.key)" :composing="composing" :fresh="fresh" :pulls="pulls" :busy="busy" :failure="failure" @fold="emit('fold', $event)" @open="emit('open', $event)" @page="emit('page', $event)" @act="emit('act', $event)" />
      </template>
      <ul v-else-if="!hand && view.rows.length" class="threads__list">
        <HomeThreadRow v-for="th in view.rows" :key="th.key" :thread="th" :composing="composing === th.key" :fresh="homeIsFresh(th, fresh)" :pull="th.card ? pulls[th.card] : undefined" :busy="busy" :failure="failure" @open="emit('open', $event)" @page="emit('page', $event)" @act="emit('act', $event)" />
      </ul>
      <div v-else class="threads__empty" data-test="threads-empty">
        <template v-if="view.typesOff">
          <p>{{ t('shell.home.threads.typesOff') }}</p>
          <button type="button" class="link" data-test="threads-all-types" @click="emit('types')">{{ t('shell.home.threads.showTypes') }}</button>
        </template>
        <template v-else>
          <p v-if="!(scope === 'hand' && notices.includes('cards'))" :class="{ 'threads__said': scope === 'hand' }">{{ empty }}</p>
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
