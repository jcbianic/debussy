<script setup lang="ts">
// The field of a card's conversation: the draft written to the handler, or, when there is a target (`CardTalkTarget`), the answer to its
// ask: a chip « En réponse à : … ✕ » says so and ✕ gives back the free message (the draft stays); the first kind of answer the line
// takes is the field's own send, the others are quiet buttons by the chip. `other` (a question of a questionnaire, « Autre… ») is another aim: the chip
// says it, and the send is `note` (the page writes the draft of that question; nothing leaves). Presenter: the draft is the page's (`message`, `files`).
import type { CardTalkTarget } from "../../utils/cardTalk";

const { t } = useI18n();
const props = defineProps<{ target: CardTalkTarget | null; other?: string | null; about: string; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const emit = defineEmits<{ tell: []; reply: [kind: string]; note: []; dismiss: [] }>();
const first = computed(() => props.target?.line.answerable[0]?.id ?? "");
const others = computed(() => props.target?.line.answerable.slice(1) ?? []);
const drafted = computed(() => !!message.value.trim() || files.value.length > 0);
const submit = () => { if (props.other) emit("note"); else if (props.target) emit("reply", first.value); else emit("tell"); };
</script>

<template>
  <div class="card-talk-field" :data-target="target?.id">
    <p v-if="other" class="card-talk-field__chip" data-test="card-talk-chip">
      <span class="card-talk-field__to">{{ t("card.asks.toOther", { text: other }) }}</span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('card.asks.drop')" :title="t('card.asks.drop')" data-test="card-talk-chip-drop" @click="emit('dismiss')" />
    </p>
    <p v-else-if="target" class="card-talk-field__chip" data-test="card-talk-chip">
      <span class="card-talk-field__to">{{ t("card.asks.to", { text: target.text.split("\n")[0] }) }}</span>
      <UButton
        v-for="k in others" :key="k.id" size="xs" color="neutral" variant="outline" :label="k.label" :loading="busy" :disabled="!drafted"
        :data-test="`card-talk-kind-${k.id}`" @click="emit('reply', k.id)"
      />
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('card.asks.drop')" :title="t('card.asks.drop')" data-test="card-talk-chip-drop" @click="emit('dismiss')" />
    </p>
    <BaseComposer
      v-model="message" v-model:files="files" :surface="target || other ? 'reply' : 'card-handler'" :about="about" :busy="busy" :failure="failure"
      :label="target || other ? t('card.asks.reply') : t('card.talk.tellHandler')" :placeholder="target || other ? t('card.asks.placeholder') : t('card.talk.tellPlaceholder')" data-test="card-tell" @submit="submit"
    />
  </div>
</template>
