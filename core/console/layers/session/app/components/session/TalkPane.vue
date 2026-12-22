<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { TalkHeadRow } from "../../utils/talkHead";

const props = withDefaults(defineProps<{
  title: string; conversations: (TalkHeadRow & { name: string })[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  persona: Persona | null; agentTo: string; send?: (text: string, files: File[]) => Promise<unknown>; files?: boolean;
  context?: string; speech?: string; placeholder?: string; start?: string; freshLabel?: string; bar?: string;
}>(), { context: "", send: undefined, files: true, speech: undefined, placeholder: undefined, start: undefined, freshLabel: undefined, bar: undefined });
const { t } = useI18n();
const speechText = computed(() => props.speech ?? t("session.talk.speech"));
const placeholderText = computed(() => props.placeholder ?? t("session.talk.placeholder"));
const startText = computed(() => props.start ?? t("session.talk.start"));
const barText = computed(() => props.bar ?? t("session.talk.bar"));
const emit = defineEmits<{ pick: [name: string]; begin: []; retitled: []; dismiss: [] }>();
const head = computed(() => sessionTalkHead(props.conversations.find((c) => c.name === props.selected), props.session ? { title: props.session.name } : null, props.fresh));
const options = computed(() => [
  ...props.conversations.map((c) => ({ id: c.name, label: c.archived ? t("session.talk.archived", { name: c.name }) : c.name })),
  { id: "", label: props.freshLabel ?? t("session.talk.fresh") },
]);
const choose = (name: string) => (name ? emit("pick", name) : emit("begin"));
</script>

<template>
  <SessionConversationRegion class="talk__body" :owner="title" :session="session && !fresh ? session.id : ''" :send="send" :composer="{ surface: 'agent-talk', dataTest: 'talk', label: speechText, placeholder: placeholderText, files }" @retitled="emit('retitled')">
    <template #head="{ persona: spoken, retitle, busy, failure }">
      <SessionTalkHead :head="head" :persona="spoken ?? persona" :agent-to="agentTo" :session-to="session && !fresh ? sessionPath(session) : ''" :busy="busy" :retitle-failure="failure" @retitle="retitle" @dismiss="emit('dismiss')">
        <template v-if="session && !fresh" #session>
          <UButton :to="sessionPath(session)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('session.talk.session')" data-test="talk-page" />
        </template>
      </SessionTalkHead>
    </template>
    <p v-if="context" class="talk__context" data-test="talk-context">{{ context }}</p>
    <div v-if="conversations.length" class="talk__bar" data-test="talks">
      <BaseSegmented :model-value="fresh ? '' : selected" :options="options" :label="barText" data-test="talk-pick" @update:model-value="choose" />
    </div>
    <template #empty="{ reading }"><BaseEmpty>{{ reading ? t('session.talk.reading') : startText }}</BaseEmpty></template>
  </SessionConversationRegion>
</template>
