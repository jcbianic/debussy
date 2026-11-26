<script setup lang="ts">
// What a card's branch changed, in two columns: its files stacked on the left by repository, each under its head (`CardChangeRepo`: what was
// compared, and what is missing), the diff of the open file on the right. Nothing read yet says so, and so does a failed read; a card on no board has
// no repository to read. The handler holds the open file (`selected`); this draws it and emits `select` and `reread`.
import type { CardChange, CardDiffSource, CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ files: readonly CardChange[] | null; sources?: readonly CardDiffSource[]; selected?: CardChange | null; busy?: boolean; failure?: string; queue?: readonly CardReviewComment[]; sending?: boolean; sendFailure?: string }>();
const emit = defineEmits<{ reread: []; select: [key: string]; comment: [c: CardReviewComment]; send: []; discard: [index: number]; amend: [index: number, text: string, files: File[]] }>();
const pending = computed(() => (props.queue ?? []).reduce<Record<string, number>>((n, c) => ({ ...n, [c.path]: (n[c.path] ?? 0) + 1 }), {}));
const groups = computed(() => cardDiffGroups(props.files ?? [], props.sources ?? []));
const open = computed(() => props.selected ?? props.files?.[0] ?? null);
const lacking = computed(() => (props.sources ?? []).some((x) => x.missing));
</script>

<template>
  <div class="card-changes" data-test="card-changes">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <BaseEmpty v-else-if="!files">{{ busy ? t("card.changes.reading") : t("card.changes.unread") }}</BaseEmpty>
    <BaseEmpty v-else-if="!sources?.length">{{ t("card.changes.noRepository") }}</BaseEmpty>
    <div v-else class="card-changes__cols">
      <div class="card-changes__side">
        <template v-for="g in groups" :key="g.source.repository">
          <CardChangeRepo :source="g.source" @reread="emit('reread')" />
          <CardChangeFiles v-if="g.files.length" :files="g.files" :selected="open" :pending="pending" @select="(k) => emit('select', k)" />
        </template>
        <CardChangeQueue :queue="queue ?? []" :sending="sending" :failure="sendFailure" @send="emit('send')" @discard="(i) => emit('discard', i)" @amend="(i, t, f) => emit('amend', i, t, f)" />
      </div>
      <CardChangeDiff v-if="open" :file="open" :queued="queue" @comment="(c) => emit('comment', c)" />
      <BaseEmpty v-else-if="lacking">{{ t("card.changes.nothing") }}</BaseEmpty>
    </div>
  </div>
</template>
