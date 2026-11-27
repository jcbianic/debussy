<script setup lang="ts">
// « Fils »: the conversations held off the boards, as the Home orders them (`homeThreadView`: yours first, then what failed, what works, what waits, what rests, what
// is closed). A segmented filter by state (the band's counters are its shortcuts) and a toggle per type; the foot counts the threads closed for more than 24 h, which
// « Clos » shows over 7 days. A read that failed says so and is never an empty list. Presenter: the view, the scope and the types kept come from the Home.
import type { HomeRead, HomeScope, HomeThread, HomeThreadView, ThreadType } from "~/utils/home";

const props = defineProps<{ view: HomeThreadView; scope: HomeScope; types: readonly ThreadType[]; read: HomeRead; cards: number }>();
const emit = defineEmits<{ scope: [scope: HomeScope]; type: [type: ThreadType]; types: []; open: [thread: HomeThread]; page: [thread: HomeThread] }>();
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
const ICONS: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark" };
const typeName = (k: ThreadType) => t(`shell.home.threads.types.${k}` as never);
const shown = (k: ThreadType) => props.types.includes(k);
const empty = computed(() => t(`shell.home.threads.empty.${props.scope === "" ? "all" : props.scope}` as never));
</script>

<template>
  <section class="threads" :aria-label="t('shell.home.threads.title')" data-test="home-threads">
    <header class="threads__head">
      <h2>{{ t('shell.home.threads.title') }}<small>{{ t('shell.home.threads.scope') }}</small></h2>
      <BaseSegmented :model-value="scope" :options="scopes" :label="t('shell.home.threads.label')" data-test="threads-scope" @update:model-value="(s) => emit('scope', s)" />
      <div class="threads__types" role="group" :aria-label="t('shell.home.threads.typesLabel')" data-test="threads-types">
        <button v-for="k in THREAD_TYPES" :key="k" type="button" :aria-pressed="shown(k)" :title="shown(k) ? typeName(k) : t('shell.home.threads.typeHidden', { type: typeName(k) })" :aria-label="typeName(k)" :data-type="k" @click="emit('type', k)">
          <UIcon :name="ICONS[k]" class="icon-s" />
        </button>
      </div>
    </header>
    <BaseNotice v-if="read === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="threads-failed">{{ t('shell.home.threads.failedRead') }}</BaseNotice>
    <div v-else-if="read === 'loading'" class="threads__ghosts" aria-busy="true" :aria-label="t('shell.home.threads.reading')" data-test="threads-loading">
      <div v-for="w in [60, 44, 52]" :key="w" class="threads__ghost"><i /><i /><i :style="{ width: `${w}%` }" /></div>
    </div>
    <template v-else>
      <ul v-if="view.rows.length" class="threads__list">
        <HomeThreadRow v-for="th in view.rows" :key="th.key" :thread="th" @open="emit('open', $event)" @page="emit('page', $event)" />
      </ul>
      <div v-else class="threads__empty" data-test="threads-empty">
        <template v-if="view.typesOff">
          <p>{{ t('shell.home.threads.typesOff') }}</p>
          <button type="button" class="link" data-test="threads-all-types" @click="emit('types')">{{ t('shell.home.threads.showTypes') }}</button>
        </template>
        <template v-else>
          <p :class="{ 'threads__said': scope === 'hand' }">{{ empty }}</p>
          <p v-if="scope === 'hand' && cards">{{ t('shell.home.threads.cardsWait', { n: cards }) }}</p>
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
