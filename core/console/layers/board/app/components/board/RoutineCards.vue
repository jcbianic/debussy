<script setup lang="ts">
import type { BoardRoutineCard, BoardRoutineCardsRead } from "../../utils/boardRoutines";

defineProps<{ cards: BoardRoutineCard[]; total: number; activity: BoardRoutineCardsRead["activity"]; states: readonly { id: string; label: string; end: string }[]; now: number; failure: string }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
</script>

<template>
  <section class="routine-cards" data-test="routine-cards">
    <p class="stewards-panel__label">{{ t('board.routines.cards') }} <small v-if="total" class="num" data-test="routine-cards-count">· {{ boardRoutineCardsCount(cards.length, total, tongue) }}</small></p>
    <ol v-if="cards.length" class="routine-cards__list" :aria-label="t('board.routines.cardsList')">
      <li v-for="c in cards" :key="c.id">
        <NuxtLink :to="cardPath(c)" class="routine-card" data-test="routine-card">
          <span class="routine-card__n num">{{ t('board.line.rank', { rank: c.id }) }}</span>
          <span class="routine-card__title">{{ c.title }}</span>
          <time class="routine-card__at num" :datetime="c.created_at">{{ ago(c.created_at, now) }}</time>
          <span class="routine-card__state">{{ boardRoutineCardState(c, activity[String(c.id)], states, tongue) }}</span>
        </NuxtLink>
      </li>
    </ol>
    <p v-else-if="!failure" class="routine-cards__none" data-test="routine-cards-none">{{ t('board.routines.cardsNone') }}</p>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="routine-cards-error">{{ t('board.routines.cardsFailure') }} {{ failure }}</BaseNotice>
  </section>
</template>
