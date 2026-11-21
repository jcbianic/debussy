<script setup lang="ts">
// « À traiter »: what waits for the Director, in two parts the domain computed: the cards that ask an answer or await a verdict (or whose handler was stopped for a missing tool, its reason on its line), set out by
// board (the board's name and tint, how many of its cards wait), the longest wait first, and what the instance says waits (its attention).
// Each line leads to where the gesture is made; a gesture with a stake (restart, update) stays on its page. A source that failed says so
// and never reads as « nothing waits ». Presenter: the groups, the reads and the clock come from the Home.
import type { Schemas } from "~/utils/gateway.gen";
import type { HomeGroup, HomeRead } from "~/utils/home";

defineProps<{ groups: readonly HomeGroup[]; items: readonly Schemas["Attention"][]; cards: HomeRead; attention: HomeRead; now: number }>();
const attentionTo = (a: Schemas["Attention"]) => (a.act === "open" && a.session ? sessionPath({ id: a.session }) : "/instance");
const { t } = useI18n();
const { lasting } = useFormat();
const tongue = useTongue();
const attentionGo = (a: Schemas["Attention"]) => (a.act === "open" ? t("shell.home.seeSession") : t("shell.home.seeInstance"));
</script>

<template>
  <section class="home-awaiting" :aria-label="t('shell.home.awaiting')" data-test="home-awaiting">
    <BaseNotice v-if="cards === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="home-cards-failed">
      {{ t('shell.home.cardsFailed') }}
    </BaseNotice>
    <BaseNotice v-if="attention === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="home-attention-failed">
      {{ t('shell.home.attentionFailed') }}
    </BaseNotice>
    <p v-if="cards === 'loading' || attention === 'loading'" class="home-quiet" data-test="home-loading">{{ t('shell.home.loading') }}</p>

    <article v-for="g in groups" :key="g.board.id" class="home-group" :data-tint="g.board.color || undefined" :data-test="`home-group-${g.board.id}`">
      <header class="home-group__head">
        <BaseMark :icon="g.board.icon ? `i-lucide-${g.board.icon}` : 'i-lucide-layout-dashboard'" :tint="g.board.color" />
        <h2>{{ g.board.name }}</h2>
        <BasePill tone="warn" data-test="home-group-count">{{ g.cards.length }}</BasePill>
        <BasePill v-if="g.late" tone="bad" outline data-test="home-group-late">{{ t('shell.home.late', { n: g.late }) }}</BasePill>
      </header>
      <ul class="home-list">
        <li v-for="a in g.cards" :key="a.card.id">
          <NuxtLink :to="cardPath(a.card)" class="home-row" :data-late="a.late || undefined" :data-test="`home-card-${a.card.id}`">
            <span class="home-row__text"><b>{{ a.card.title }}</b><span class="num">{{ t('shell.home.since', { id: a.card.id, span: lasting(cardAge(a.since, now)) }) }}</span><span v-if="a.why" data-test="home-card-why">{{ a.why }}</span></span>
            <span class="home-row__go" data-test="home-card-gesture">{{ homeGesture(a, tongue) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></span>
          </NuxtLink>
        </li>
      </ul>
    </article>

    <article v-if="items.length" class="home-group" data-test="home-instance">
      <header class="home-group__head">
        <BaseMark icon="i-lucide-box" />
        <h2>{{ t('shell.home.instance') }}</h2>
        <BasePill tone="warn">{{ items.length }}</BasePill>
      </header>
      <ul class="home-list">
        <li v-for="a in items" :key="a.kind">
          <NuxtLink :to="attentionTo(a)" class="home-row" :data-tone="a.tone" :data-test="`home-attention-${a.kind}`">
            <span class="home-row__text"><b>{{ attentionWords(a, tongue).title }}</b><span v-if="attentionWords(a, tongue).detail">{{ attentionWords(a, tongue).detail }}</span></span>
            <span class="home-row__go">{{ attentionGo(a) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></span>
          </NuxtLink>
        </li>
      </ul>
    </article>
  </section>
</template>
