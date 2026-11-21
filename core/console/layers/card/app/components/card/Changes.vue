<script setup lang="ts">
// What a card's branch changed, in two columns: its files stacked on the left, the diff of the open one on the right. Nothing read yet says so,
// and so does a failed read; a card with no branch has nothing to review (`branch` empty). The handler holds the open file (`selected`); this draws it and emits `select`.
import type { CardChange, CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ files: readonly CardChange[] | null; selected?: CardChange | null; branch?: string | null; busy?: boolean; failure?: string; queue?: readonly CardReviewComment[]; sending?: boolean; sendFailure?: string }>();
const emit = defineEmits<{ select: [key: string]; comment: [c: CardReviewComment]; send: []; discard: [index: number]; amend: [index: number, text: string, files: File[]] }>();
const pending = computed(() => (props.queue ?? []).reduce<Record<string, number>>((n, c) => ({ ...n, [c.path]: (n[c.path] ?? 0) + 1 }), {}));
</script>

<template>
  <div class="card-changes" data-test="card-changes">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <BaseEmpty v-else-if="!files">{{ busy ? t("card.changes.reading") : t("card.changes.unread") }}</BaseEmpty>
    <BaseEmpty v-else-if="branch === ''">{{ t("card.changes.noBranch") }}</BaseEmpty>
    <BaseEmpty v-else-if="!files.length">{{ t("card.changes.none") }}</BaseEmpty>
    <div v-else class="card-changes__cols">
      <div class="card-changes__side">
        <CardChangeFiles :files="files" :selected="selected ?? files[0] ?? null" :pending="pending" @select="(k) => emit('select', k)" />
        <CardChangeQueue :queue="queue ?? []" :sending="sending" :failure="sendFailure" @send="emit('send')" @discard="(i) => emit('discard', i)" @amend="(i, t, f) => emit('amend', i, t, f)" />
      </div>
      <CardChangeDiff v-if="selected ?? files[0]" :file="(selected ?? files[0])!" :queued="queue" @comment="(c) => emit('comment', c)" />
    </div>
  </div>
</template>
