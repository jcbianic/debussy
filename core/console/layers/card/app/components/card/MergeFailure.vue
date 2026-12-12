<script setup lang="ts">
// What the last attempt to merge a pull request left, under the head of its repository (card 471): its outcome in words (failed, past its delay, command well but the pull request
// still open, interrupted), its code, the end of its output and « Réessayer ». It stays until the next attempt ends or the pull request is merged; the brick says all of it. Presenter.
import type { CardMergeView } from "../../utils/cards.ts";

const props = defineProps<{ merge: CardMergeView | null; now: number }>();
const emit = defineEmits<{ retry: [] }>();
const { t } = useI18n();
const { ago } = useFormat();
const shown = computed(() => (props.merge && (props.merge.state === "failed" || props.merge.state === "interrupted") ? props.merge : null));
const words = computed(() => {
  if (shown.value?.state === "interrupted") return t("card.changes.merge.interrupted");
  return shown.value?.outcome === "timeout" ? t("card.changes.merge.timeout") : shown.value?.outcome === "unmerged" ? t("card.changes.merge.unmerged") : t("card.changes.merge.failed");
});
const blocked = computed(() => shown.value?.blocked === "WORKING");
const again = () => { if (!blocked.value) emit("retry"); };
</script>

<template>
  <div v-if="shown" class="card-merge-failure" role="alert" data-test="card-merge-failure">
    <header>
      <UIcon name="i-lucide-circle-x" class="icon-m" /><b>{{ words }}</b>
      <span v-if="shown.code !== null" class="mono num">{{ t("card.changes.merge.code", { code: shown.code }) }}</span>
      <span v-if="shown.by_name || shown.at" class="mono">{{ [shown.by_name && t("card.changes.merge.by", { name: shown.by_name }), shown.at && ago(shown.at, now)].filter(Boolean).join(" · ") }}</span>
    </header>
    <BaseCode v-if="shown.tail" :text="shown.tail" of="text" :aria-label="t('card.changes.merge.output')" />
    <footer>
      <button type="button" class="card-merge__no" :aria-disabled="blocked ? 'true' : undefined" :title="blocked ? t('card.changes.merge.working') : undefined" data-test="card-merge-retry" @click="again"><UIcon name="i-lucide-rotate-ccw" class="icon-s" />{{ t("card.changes.merge.retry") }}</button>
    </footer>
  </div>
</template>
