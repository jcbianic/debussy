<script setup lang="ts">
// The « Fusionner » button of a repository's head (card 471), and its confirmation in a popover: `#N · title`, the base, the command of the board in mono; the focus is on
// « Fusionner #N », Enter merges and Esc closes without launching anything. Dimmed (aria-disabled, never disabled: a disabled button drops the focus) while an agent works on the
// card, its reason in the tip, and while a merge runs (« Fusion… », a fixed icon: the console rests). Nothing is deduced here: the brick says it all. Presenter.
import type { CardMergeView } from "../../utils/cards.ts";

const props = defineProps<{ merge: CardMergeView | null; merging?: boolean }>();
const emit = defineEmits<{ merge: [] }>();
const { t } = useI18n();
const open = ref(false);
const running = computed(() => !!props.merging || props.merge?.state === "running");
const locked = computed(() => running.value || props.merge?.blocked === "WORKING");
const tip = computed(() => (props.merge?.blocked === "WORKING" ? t("card.changes.merge.working") : t("card.changes.merge.ask", { n: props.merge?.number ?? 0 })));
const toggle = (to: boolean) => { open.value = to && !locked.value; };
const go = () => { open.value = false; emit("merge"); };
/** Asks the same question as a click: « Réessayer » of a failure opens it (the button of a failed merge is still there). */
const ask = () => toggle(true);
defineExpose({ ask });
</script>

<template>
  <span v-if="merge" class="card-merge" data-test="card-merge-root">
    <UPopover :open="open" :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'card-merge__pop' }" @update:open="toggle">
      <button type="button" class="card-merge__btn" :aria-disabled="locked ? 'true' : undefined" :aria-busy="running ? 'true' : undefined" :aria-expanded="open" aria-haspopup="dialog" :title="tip" data-test="card-merge">
        <UIcon :name="running ? 'i-lucide-loader' : 'i-lucide-git-merge'" class="icon-s" />{{ running ? t("card.changes.merge.running") : t("card.changes.merge.label") }}
      </button>
      <template #content>
        <div class="card-merge__sheet" role="dialog" :aria-label="t('card.changes.merge.ask', { n: merge.number })" data-test="card-merge-pop">
          <h2><UIcon name="i-lucide-git-pull-request" class="icon-s" /><span class="num">#{{ merge.number }}</span><span class="card-merge__title" :title="merge.title">{{ merge.title }}</span></h2>
          <p v-if="merge.base" class="mono card-merge__base"><UIcon name="i-lucide-git-branch" class="icon-s" />{{ t("card.changes.merge.base", { base: merge.base }) }}</p>
          <div>
            <small class="card-merge__lab">{{ t("card.changes.merge.command") }}</small>
            <code class="mono card-merge__cmd" data-test="card-merge-command">{{ merge.command.join(" ") }}</code>
          </div>
          <div class="card-merge__act">
            <button type="button" class="card-merge__go" data-test="card-merge-go" @click="go"><UIcon name="i-lucide-git-merge" class="icon-s" />{{ t("card.changes.merge.confirm", { n: merge.number }) }}</button>
            <button type="button" class="card-merge__no" data-test="card-merge-cancel" @click="open = false">{{ t("card.changes.merge.cancel") }}</button>
            <small class="card-merge__keys mono">{{ t("card.changes.merge.keys") }}</small>
          </div>
        </div>
      </template>
    </UPopover>
    <span v-if="merge.blocked === 'WORKING'" class="card-merge__why" data-test="card-merge-why"><UIcon name="i-lucide-bot" class="icon-s" />{{ t("card.changes.merge.whyWorking") }}</span>
  </span>
</template>
