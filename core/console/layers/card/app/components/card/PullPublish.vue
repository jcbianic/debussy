<script setup lang="ts">
// The « Publier sur la PR (n) » button of a repository's pull request (card 545), its confirmation in a popover on the model of « Fusionner »: `#N · title`, how many comments go, the board's command in mono;
// the focus is on « Publier sur #N », Enter publishes and Esc closes without launching anything (a publication on GitHub is not taken back). `n` counts what the Director sent and no publication carried yet.
// Dimmed (aria-disabled, never disabled: a disabled button drops the focus) when n is 0, when the board cites no recipe, or while a publication is unsettled, its reason in the tip; « Publication… » with a
// fixed icon while it runs. After it, n is 0 and a pill links the pull request (`url`) and says what went on lines and in the body. Nothing is deduced here: the brick says it all. Presenter.
import type { CardPublishView } from "../../utils/cards.ts";

const props = defineProps<{ publish: CardPublishView | null; publishing?: boolean; url?: string }>();
const emit = defineEmits<{ publish: [] }>();
const { t } = useI18n();
const open = ref(false);
const n = computed(() => props.publish?.count ?? 0);
const number = computed(() => props.publish?.number ?? 0);
const locked = computed(() => !!props.publishing || n.value === 0 || !!props.publish?.blocked);
const done = computed(() => !!props.publish && (props.publish.lines > 0 || props.publish.body > 0));
const tip = computed(() => {
  const p = props.publish;
  if (!p) return "";
  if (p.blocked === "RECIPE") return t("card.publish.noRecipe");
  if (p.blocked === "PUBLISHING") return t("card.publish.unsettled", { number: p.number });
  if (p.count === 0) return done.value ? t("card.publish.done", { number: p.number }) : t("card.publish.nothing");
  return t("card.publish.ask", { n: p.count, number: p.number }, p.count);
});
const toggle = (to: boolean) => { open.value = to && !locked.value; };
const go = () => { open.value = false; emit("publish"); };
</script>

<template>
  <span v-if="publish" class="card-publish" data-test="card-publish-root">
    <UPopover :open="open" :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'card-merge__pop' }" @update:open="toggle">
      <button type="button" class="card-publish__btn" :aria-disabled="locked ? 'true' : undefined" :aria-busy="publishing ? 'true' : undefined" :aria-expanded="open" aria-haspopup="dialog" :aria-label="`${publishing ? t('card.publish.running') : t('card.publish.label')} ${n}`" :title="tip" data-test="card-publish">
        <UIcon :name="publishing ? 'i-lucide-loader' : 'i-lucide-git-pull-request'" class="icon-s" /><span class="card-publish__label">{{ publishing ? t("card.publish.running") : t("card.publish.label") }}</span> <span class="num" data-test="card-publish-count">{{ n }}</span>
      </button>
      <template #content>
        <div class="card-merge__sheet" role="dialog" :aria-label="t('card.publish.sheet', { number })" data-test="card-publish-pop">
          <h2><UIcon name="i-lucide-git-pull-request" class="icon-s" /><span class="num">#{{ number }}</span><span class="card-merge__title" :title="publish.title">{{ publish.title }}</span></h2>
          <p class="card-merge__base">{{ t("card.publish.comments", { n }, n) }}</p>
          <div>
            <small class="card-merge__lab">{{ t("card.publish.command") }}</small>
            <code class="mono card-merge__cmd" data-test="card-publish-command">{{ publish.command.join(" ") }}</code>
          </div>
          <div class="card-merge__act">
            <button type="button" class="card-merge__go" data-test="card-publish-go" @click="go"><UIcon name="i-lucide-git-pull-request" class="icon-s" />{{ t("card.publish.confirm", { number }) }}</button>
            <button type="button" class="card-merge__no" data-test="card-publish-cancel" @click="open = false">{{ t("card.publish.cancel") }}</button>
            <small class="card-merge__keys mono">{{ t("card.publish.keys") }}</small>
          </div>
        </div>
      </template>
    </UPopover>
    <a v-if="done && url" class="card-publish__done" :href="url" target="_blank" rel="noopener noreferrer" :title="t('card.publish.published', { number, lines: publish.lines, body: publish.body })" data-test="card-publish-done"><UIcon name="i-lucide-check" class="icon-s" />#{{ number }} · {{ publish.lines }} · {{ publish.body }}</a>
  </span>
</template>
