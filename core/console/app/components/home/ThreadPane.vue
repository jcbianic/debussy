<script setup lang="ts">
// The reading of one conversation, beside the list: its head, the closings or the state in their place, the exchange (the session layer's region) and the field, whose text is the Home's.
import type { Component } from "vue";
import type { HomeBoard, HomeFailed, HomeThread, ThreadOutcome } from "~/utils/home";
import type { PilePlace } from "~/utils/threadPile";
import { followHeight } from "../../utils/threadsReframe.ts";

const props = withDefaults(defineProps<{ thread: HomeThread; place: PilePlace; region: Component; board?: HomeBoard | null; keys?: { prev: readonly string[]; next: readonly string[] }; last?: { key: string; title: string; outcome: ThreadOutcome } | null; draft?: string; busy?: boolean; failed?: HomeFailed | null }>(), { board: null, keys: undefined, last: null, draft: "", busy: false, failed: null });
const emit = defineEmits<{ step: [by: 1 | -1]; hide: []; close: [outcome: "done" | "dropped"]; draft: [text: string]; send: [text: string]; review: [key: string] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const label = useLabel();
const closable = computed(() => homeCanClose(props.thread));
// In the place of the closings: why there are none.
const state = computed(() => {
  const th = props.thread;
  if (th.state === "agent" || (th.state === "closed" && th.working)) return { icon: "i-lucide-play", said: t("shell.home.threads.read.working", { agent: th.agent || th.title }) };
  if (th.state === "queued") return { icon: "i-lucide-pause", said: t("shell.home.threads.queued") };
  if (th.state === "closed") return { icon: th.outcome === "dropped" ? "i-lucide-x" : "i-lucide-check", said: th.outcome ? label(THREAD_OUTCOME_WORDS[th.outcome]) : t("shell.home.threads.closed") };
  if (th.direct) return { icon: "i-lucide-circle-alert", said: t("shell.home.threads.failed") };   // it closes on its own page
  return { icon: "i-lucide-play", said: t("shell.home.threads.read.delegated") };
});
const refusal = computed(() => (props.failed?.key === props.thread.key ? props.failed : null));
const answerable = computed(() => homeCanReply(props.thread) && !!props.thread.door);
const text = computed({ get: () => props.draft, set: (said: string) => emit("draft", said) });
const send = () => { const said = text.value.trim(); if (said) emit("send", said); };
const root = ref<HTMLElement | null>(null);
// The height goes from where the pane really starts to the foot of the window, so that the field shows without a scroll.
let off = () => {};
onMounted(() => { off = followHeight(() => root.value); });
onBeforeUnmount(() => off());
</script>

<template>
  <section ref="root" class="read" :aria-label="t('shell.home.threads.read.label')" data-test="home-read">
    <header class="read__head">
      <UButton class="read__back" color="neutral" variant="ghost" icon="i-lucide-arrow-left" :aria-label="t('shell.home.threads.read.back')" data-test="read-back" @click="emit('hide')" />
      <BasePersonaFace v-if="thread.agent" class="read__face" :voice="{ name: thread.agent, face: null }" size="m" />
      <h2 class="read__title" tabindex="-1" data-test="thread-title">{{ thread.title }}</h2>
      <HomeThreadPile :place="place" :title="thread.title" :keys="keys" @step="emit('step', $event)" />
      <UButton class="read__hide" color="neutral" variant="ghost" size="sm" icon="i-lucide-x" :aria-label="t('shell.home.threads.read.hide')" data-test="thread-hide" @click="emit('hide')" />
    </header>
    <div class="read__acts">
      <span class="read__meta">
        <BaseMark v-if="board" :icon="board.icon ? `i-lucide-${board.icon}` : 'i-lucide-layout-dashboard'" :tint="board.color" :title="board.name" />
        <span>{{ thread.direct ? t('shell.home.threads.direct') : thread.agent }}</span>
        <span class="num">{{ t('shell.home.threads.since', { span: lasting(Math.max(60, thread.minutes * 60)) }) }}</span>
        <UButton v-if="thread.session" :to="sessionPath({ id: thread.session })" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :aria-label="t('shell.home.threads.read.session')" data-test="thread-page" />
      </span>
      <HomeThreadClose v-if="closable" :busy="busy" :of="thread.title" @close="emit('close', $event)" />
      <span v-else class="read__state" data-test="read-state"><UIcon :name="state.icon" class="icon-s" />{{ state.said }}</span>
    </div>
    <p v-if="last" class="read__last" data-test="read-last">
      <UIcon :name="last.outcome === 'dropped' ? 'i-lucide-x' : 'i-lucide-check'" class="icon-s" />
      <span>{{ last.title }} · {{ label(THREAD_OUTCOME_WORDS[last.outcome]) }}</span>
      <button type="button" class="link" @click="emit('review', last.key)">{{ t('shell.home.threads.read.review') }}</button>
    </p>
    <p v-if="refusal?.act === 'close'" class="thread__refused" role="alert" data-test="read-refused"><UIcon name="i-lucide-circle-alert" class="icon-s" />{{ t('shell.home.threads.closing.refusedBecause', { why: refusal.why }) }}</p>
    <div class="read__body talk__body">
      <!-- The class reaches the region's body, so that the exchange takes the pane's height and scrolls by itself: it then opens on its end. -->
      <component :is="region" :key="thread.key" class="read__chat" :session="thread.session" :moved="`${thread.state}:${thread.since}`">
        <template #empty="{ reading }"><BaseEmpty v-if="reading" data-test="thread-reading">{{ t('shell.home.threads.read.reading') }}</BaseEmpty></template>
        <!-- Never empty: Vue would draw the region's own field in its place, which writes elsewhere. -->
        <template #field>
          <div data-test="read-field">
            <BaseComposer v-if="answerable" v-model="text" surface="reply" :busy="busy" :failure="refusal?.act === 'send' ? refusal.why : ''" :label="t('shell.home.threads.reply.send')" :placeholder="t('shell.home.threads.reply.placeholder', { agent: thread.agent || thread.title })" data-test="read-reply" @submit="send" />
          </div>
        </template>
      </component>
    </div>
  </section>
</template>
