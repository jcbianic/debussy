<script setup lang="ts">
// The dialog « Apprendre de ses cartes » (card 669): how many of the board's last ended cards to read, and an optional remark.
// The slot recalls the requests already open. `ended`: how many cards ended, unknown while unread.
const props = defineProps<{ from: string; fromName: string; target: string; busy: boolean; failure: string; ended?: number }>();
const open = defineModel<boolean>("open", { required: true });
const last = defineModel<number>("last", { required: true });
const message = defineModel<string>("message", { required: true });
defineEmits<{ submit: [] }>();
const { t } = useI18n();
const bounded = (v: unknown) => Math.max(1, Math.min(100, Math.trunc(Number(v)) || 1));
// Written back to the field: a bounded value equal to the one held would leave what was typed.
const set = (e: Event) => { const input = e.target as HTMLInputElement; const n = bounded(input.value); input.value = String(n); last.value = n; };
const tally = computed(() => (props.ended === undefined ? "" : last.value > props.ended ? t("board.evolve.allOf", { n: props.ended }, props.ended) : t("board.evolve.outOf", { n: props.ended }, props.ended)));
const id = useId();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('board.evolve.learn')" :submit="t('shell.evolution.send')" submit-icon="i-lucide-sprout" :busy="busy" :error="failure" @submit="$emit('submit')">
    <div class="board-learn" data-test="board-learn" :data-from="from">
      <BaseAskEvolutionTo :target="target" :from-name="fromName" />
      <div class="board-learn__field">
        <label :for="id">{{ t('board.evolve.lastCards') }}</label>
        <span class="board-learn__step">
          <UButton icon="i-lucide-minus" color="neutral" variant="ghost" :aria-label="t('board.evolve.less')" :disabled="last <= 1" data-test="board-learn-less" @click="last = bounded(last - 1)" />
          <input :id="id" type="number" inputmode="numeric" min="1" max="100" :value="last" :aria-label="t('board.evolve.howMany')" data-test="board-learn-last" @change="set">
          <UButton icon="i-lucide-plus" color="neutral" variant="ghost" :aria-label="t('board.evolve.more')" :disabled="last >= 100" data-test="board-learn-more" @click="last = bounded(last + 1)" />
        </span>
        <span v-if="tally" class="board-learn__tally num" aria-live="polite" data-test="board-learn-tally">{{ tally }}</span>
      </div>
      <BaseComposer v-model="message" surface="card-brief" mode="form" :busy="busy" :placeholder="t('board.evolve.remark')" :aria-label="t('board.evolve.remark')" data-test="board-learn-remark" @submit="$emit('submit')" />
      <span class="board-learn__hint">{{ t('board.evolve.hint') }}</span>
      <slot />
    </div>
  </BaseFormDialog>
</template>
