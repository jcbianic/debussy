<script setup lang="ts">
// Region (ADR 0104 D3): the left rail of a card. « Échange », the progress, « À vous », the pieces by group. `news` is what the page alone knows: a message not read, pieces new.
import { CARD_TALK_TAB } from "../../utils/cards.ts";
import { cardProgress } from "../../utils/cardCourse.ts";
import { cardForYou, cardForYouNext, type CardNews } from "../../utils/cardForYou.ts";
import { cardPieces } from "../../utils/cardPieces.ts";

const props = defineProps<{ card: string; tab: string; news: CardNews }>();
const emit = defineEmits<{ tab: [id: string] }>();
const { t } = useI18n();
const { detail, ready, asking, ask, require: demand, dismiss } = useCardPieces(() => props.card);
const pieces = computed(() => (detail.value ? cardPieces(detail.value, props.tab) : null));
const awaited = computed(() => (detail.value ? cardForYou(detail.value) : []));
const talks = computed(() => awaited.value.some((i) => i.kind === "conversation"));
const next = () => { const to = cardForYouNext(awaited.value, props.tab); if (to) emit("tab", to); };
await ready;
</script>

<template>
  <nav v-if="detail && pieces" class="card-course" :aria-label="t('card.pieces.label')" data-test="card-course">
    <div class="card-course__talk">
      <button type="button" class="card-it" :title="t('card.tabs.talkTitle')" :aria-current="tab === CARD_TALK_TAB || undefined" :data-tab="CARD_TALK_TAB" data-test="card-rail-talk" @click="emit('tab', CARD_TALK_TAB)">
        <UIcon name="i-lucide-messages-square" class="card-it__form" aria-hidden="true" />
        <span class="card-it__name">{{ t("card.tabs.talk") }}</span>
        <span v-if="talks" class="card-chip" data-k="you"><UIcon name="i-lucide-message-circle-question" aria-hidden="true" /><span class="sr-only">{{ t("card.pieces.answer") }}</span></span>
        <span v-else-if="news.talk && detail.handler" class="card-chip" data-k="new"><i aria-hidden="true" /><span class="sr-only">{{ t("card.pieces.unread") }}</span></span>
      </button>
      <SessionLink v-if="detail.handler" :session="detail.handler" class="card-course__session" data-test="card-rail-session" />
      <small v-else class="card-course__session" data-test="card-rail-no-session">{{ t("card.course.noSession") }}</small>
    </div>
    <CardProgress :key="card" :progress="cardProgress(detail)" />
    <button v-if="awaited.length && detail.for_reader !== false" type="button" class="card-next" :title="t('card.forYou.next')" data-test="card-rail-next" @click="next">{{ t("card.forYou.label") }} <span class="num">{{ awaited.length }}</span><UIcon name="i-lucide-arrow-right" aria-hidden="true" /></button>
    <CardPieces :key="card" :groups="pieces.groups" :count="pieces.count" :tab="tab" :fresh="news.pieces" :asking="asking" @tab="(to) => emit('tab', to)" @ask="ask" @require="demand" @dismiss="dismiss" />
  </nav>
</template>
