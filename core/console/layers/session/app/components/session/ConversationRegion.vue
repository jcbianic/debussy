<script setup lang="ts">
import type { ComposerSurface } from "~/utils/reword";

defineOptions({ inheritAttrs: false });
const props = defineProps<{
  session: string;
  send?: (text: string, files: File[]) => Promise<unknown>;
  moved?: string;
  owner?: string;
  composer?: { surface: ComposerSurface; dataTest: string; about?: string; label?: string; placeholder?: string; files?: boolean; prefill?: string; autofocus?: boolean };
}>();
const emit = defineEmits<{ retitled: []; draft: [writing: boolean]; archived: [archived: boolean] }>();
const now = useNow();
const thread = ref<{ follow: () => void } | null>(null);
defineExpose({ follow: () => thread.value?.follow() });
const { data, chat, persona, live, error, text, files, sending, annotating, submit, retitle, refresh } = useSessionTalk(() => props.session, { send: () => props.send, files: () => !props.composer || !!props.composer.files, retitled: () => emit("retitled"), owner: () => props.owner });
const prefilled = useState(`conversation-prefill-${props.owner ?? props.session}`, () => "");
watch(() => props.composer?.prefill, (v) => { if (v && (!text.value || text.value === prefilled.value)) { text.value = v; prefilled.value = v; } }, { immediate: true });
watch(() => props.moved, (next, before) => { if (next !== before) void refresh(); });
watch(text, (v) => emit("draft", !!v.trim()), { immediate: true });
watch(() => !!data.value?.session.archived, (v) => emit("archived", v), { immediate: true });
onBeforeUnmount(() => { emit("draft", false); emit("archived", false); });
const body = ref<HTMLElement | null>(null);
watch(() => !!chat.value, async () => {
  const had = !!body.value?.contains(document.activeElement) && document.activeElement instanceof HTMLTextAreaElement;
  await nextTick();
  if (had) body.value?.querySelector("textarea")?.focus({ preventScroll: true });
}, { flush: "pre" });
const who = computed(() => chat.value?.persona ?? persona.value);
// The whole text of a step, read on a click and nowhere else: what the light view says of a step's sizes tells when a step read whole was read too soon (`useChatVerbatim`).
const verbatim = useChatVerbatim(() => props.session, () => chat.value);
const busy = computed(() => sending.busy.value || annotating.busy.value);
const { t } = useI18n();
</script>

<template>
  <slot name="head" :persona="who" :session="data?.session ?? null" :retitle="retitle" :busy="busy" :failure="annotating.failure.value" />
  <div ref="body" v-bind="$attrs">
    <slot />
    <SessionChat v-if="session && chat" ref="thread" :chat="chat" :session="session" :now="now" :reads="verbatim.reads" @unfold="verbatim.read" @retry="verbatim.retry">
      <template v-if="$slots.tail" #tail><slot name="tail" :last="chat.last ?? null" /></template>
      <template v-if="$slots.lead" #lead><slot name="lead" /></template>
      <template v-if="$slots.during" #during="p"><slot name="during" v-bind="p" /></template>
      <template v-if="$slots.beneath" #beneath="p"><slot name="beneath" v-bind="p" /></template>
      <template #footer>
        <slot name="footer" />
        <slot name="field">
          <SessionConversationField v-model="text" v-model:files="files" :composer="composer" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="submit" />
        </slot>
      </template>
    </SessionChat>
    <div v-else class="conversation__start" :data-test="`${composer?.dataTest ?? 'message'}-start`">
      <BaseNotice v-if="session && error" tone="bad" icon="i-lucide-circle-alert" data-test="thread-failed">{{ t('session.thread.failed') }}</BaseNotice>
      <!-- A read that failed is not « there is none »: `empty` is not drawn, `unread` holds what a caller keeps under the failure. -->
      <slot v-if="session && error" name="unread" />
      <slot v-else name="empty" :reading="!!session" />
      <slot name="footer" />
      <slot name="field">
        <SessionConversationField v-model="text" v-model:files="files" :composer="composer" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="submit" />
      </slot>
    </div>
  </div>
</template>
