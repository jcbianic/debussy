<script setup lang="ts">
// The bar of a walkthrough, stuck under the page's header: ← and → (`go`, the step beside; disabled at a bound), « Étape n/N » and the title of the step read, and
// one pill per step, a link to its id (`#etape-n`, the query kept: to copy it or open it apart) whose click is a `go` like the arrows' (the router's own jump scrolls the window, which does not scroll where the panel does: card 549), `data-state` validated or outdated, and « k / N validées » (« Visite validée » when all are), then the basket of the review (`queued`, the comments waiting, those of the Diff tab's queue too: `send` sends them all in one batch, disabled while there is none or while it goes), or what the `finish` slot puts in its place (where a verdict awaits, the way to it: card 560). Presents only: which step is read is the region's (`at`).
const { t } = useI18n();
const route = useRoute();
const props = defineProps<{ steps: readonly { title: string; outdated: boolean; validated: boolean }[]; at: number; queued?: number; sending?: boolean }>();
const emit = defineEmits<{ go: [to: number]; send: [] }>();
const last = computed(() => props.steps.length - 1);
const done = computed(() => props.steps.filter((s) => s.validated).length);
</script>

<template>
  <div class="card-walk__bar" data-test="walk-bar">
    <button type="button" class="card-walk__nav" :disabled="at <= 0" :aria-label="t('card.walkthrough.previous')" data-test="walk-prev" @click="emit('go', at - 1)"><UIcon name="i-lucide-arrow-left" aria-hidden="true" /></button>
    <button type="button" class="card-walk__nav" :disabled="at >= last" :aria-label="t('card.walkthrough.next')" data-test="walk-next" @click="emit('go', at + 1)"><UIcon name="i-lucide-arrow-right" aria-hidden="true" /></button>
    <span class="num" data-test="walk-bar-rank">{{ t("card.walkthrough.bar", { at: at + 1, of: steps.length }) }}</span>
    <b class="card-walk__bar-title" data-test="walk-bar-title">{{ steps[at]?.title }}</b>
    <nav class="card-walk__bar-pills" :aria-label="t('card.walkthrough.stepsNav')">
      <NuxtLink v-for="(s, i) in steps" :key="i" :to="{ query: route.query, hash: '#' + cardWalkStepId(i) }" replace :aria-current="i === at ? 'step' : undefined" :aria-label="t('card.walkthrough.pill', { at: i + 1, title: s.title })" :data-state="s.outdated ? 'outdated' : s.validated ? 'validated' : undefined" data-test="walk-bar-pill" @click.prevent="emit('go', i)">{{ i + 1 }}</NuxtLink>
    </nav>
    <span class="num" :data-done="done === steps.length || undefined" data-test="walk-bar-count">{{ done === steps.length ? t("card.walkthrough.allValidated") : t("card.walkthrough.seenCount", { k: done, n: steps.length }) }}</span>
    <slot name="finish">
      <UButton color="success" size="sm" icon="i-lucide-message-square-check" :loading="sending" :disabled="!queued || sending" :aria-label="`${t('card.review.finish')} ${queued ?? 0}`" class="card-walk__basket" data-test="walk-bar-basket" @click="emit('send')">
        <span class="card-walk__basket-label">{{ t("card.review.finish") }}</span> <span class="num" data-test="walk-bar-basket-count">{{ queued ?? 0 }}</span>
      </UButton>
    </slot>
    <slot name="publish" />
  </div>
</template>
