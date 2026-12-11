<script setup lang="ts">
// The bar of a walkthrough, stuck under the page's header: ← and → (`go`, the step beside; disabled at a bound), « Étape n/N » and the title of the step read, and the menu « Étapes »,
// every step a link to its id (`#etape-n`, the query kept, no new history entry) with the outdated ones marked. Presents only: which step is read is the region's (`at`).
const { t } = useI18n();
const route = useRoute();
const props = defineProps<{ steps: readonly { title: string; outdated: boolean }[]; at: number }>();
const emit = defineEmits<{ go: [to: number] }>();
const last = computed(() => props.steps.length - 1);
</script>

<template>
  <div class="card-walk__bar" data-test="walk-bar">
    <button type="button" :disabled="at <= 0" :aria-label="t('card.walkthrough.previous')" data-test="walk-prev" @click="emit('go', at - 1)"><UIcon name="i-lucide-arrow-left" aria-hidden="true" /></button>
    <button type="button" :disabled="at >= last" :aria-label="t('card.walkthrough.next')" data-test="walk-next" @click="emit('go', at + 1)"><UIcon name="i-lucide-arrow-right" aria-hidden="true" /></button>
    <span class="num" data-test="walk-bar-rank">{{ t("card.walkthrough.bar", { at: at + 1, of: steps.length }) }}</span>
    <b class="card-walk__bar-title" data-test="walk-bar-title">{{ steps[at]?.title }}</b>
    <details class="card-walk__menu" data-test="walk-menu">
      <summary>{{ t("card.walkthrough.menu") }}</summary>
      <ol>
        <li v-for="(s, i) in steps" :key="i">
          <NuxtLink :to="{ query: route.query, hash: '#' + cardWalkStepId(i) }" replace :aria-current="i === at ? 'step' : undefined" :data-outdated="s.outdated || undefined" data-test="walk-menu-item">
            <span class="num">{{ i + 1 }}</span><span>{{ s.title }}</span><BasePill v-if="s.outdated" tone="warn">{{ t("card.walkthrough.outdated") }}</BasePill>
          </NuxtLink>
        </li>
      </ol>
    </details>
  </div>
</template>
