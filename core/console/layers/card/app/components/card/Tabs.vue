<script setup lang="ts">
// A card's tabs, by category: its types of artifact as its board files them (a count each, a dot when a decision awaits on it or a
// question is open, a mark when the Director asked for it: how, deposited or not), then, as Observabilité, what every card has: its talk with its handler, its diff (the files its sessions changed), its journal and its timeline (the journal told
// as time). The page says which is open; a click asks for another.
import type { CardDemand, CardGroup } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
withDefaults(defineProps<{ groups: readonly CardGroup[]; active: string; journal: number; diff?: number | null; live?: boolean; unread?: boolean; demands?: readonly CardDemand[] }>(), { diff: null, live: false, unread: false, demands: () => [] });
const TAB_ICONS: Record<string, string> = { questionnaire: "i-lucide-list-checks", link: "i-lucide-link" };
const emit = defineEmits<{ select: [id: string] }>();
</script>

<template>
  <nav class="card-tabs" :aria-label="t('card.tabs.views')" data-test="card-tabs">
    <div class="card-tabs__group card-tabs__group--talk">
      <p class="card-tabs__label">{{ t("card.tabs.handler") }}</p>
      <ul role="tablist">
        <li>
          <button :id="`card-tab-${CARD_TALK_TAB}`" type="button" role="tab" class="card-tab card-tab--talk" :aria-selected="active === CARD_TALK_TAB" data-test="card-tab-talk" @click="emit('select', CARD_TALK_TAB)">
            <UIcon name="i-lucide-messages-square" /><span class="card-tab__label">{{ t("card.tabs.talk") }}</span><span v-if="live" class="card-tab__live" :title="t('card.tabs.live')" /><span v-if="unread && active !== CARD_TALK_TAB" class="card-tab__dot" :title="t('card.tabs.unread')" data-test="card-talk-unread" />
          </button>
        </li>
      </ul>
    </div>
    <div v-for="(g, i) in groups" :key="g.label || i" class="card-tabs__group">
      <p class="card-tabs__label">{{ g.label || t("card.tabs.artifacts") }}</p>
      <ul role="tablist">
        <li v-for="tab in g.types" :key="tab.type">
          <button
            :id="`card-tab-${tab.type}`" type="button" role="tab" class="card-tab" :aria-selected="active === tab.type" :data-empty="!tab.count || undefined"
            :title="tab.description || undefined" :data-test="`card-tab-${tab.type}`" @click="emit('select', tab.type)"
          >
            <UIcon :name="TAB_ICONS[tab.form] ?? 'i-lucide-file-text'" />
            <span class="card-tab__label">{{ tab.label }}</span>
            <span v-if="cardDemandMark(demands, tab.type, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(demands, tab.type, tongue)" :title="cardDemandMark(demands, tab.type, tongue)" :data-missing="demands.some((d) => d.type === tab.type && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span>
            <span v-if="tab.awaited || tab.open" class="card-tab__dot" :title="tab.awaited ? t('card.tabs.awaited') : t('card.tabs.openQuestions', { n: tab.open })" />
            <span class="card-tab__count num" :data-test="`card-tab-count-${tab.type}`">{{ tab.form === "questionnaire" ? `${tab.answered}/${tab.questions}` : tab.count }}</span>
          </button>
        </li>
      </ul>
    </div>
    <div class="card-tabs__group">
      <p class="card-tabs__label">{{ t("card.tabs.observability") }}</p>
      <ul role="tablist">
        <li>
          <button id="card-tab-diff" type="button" role="tab" class="card-tab" :aria-selected="active === 'diff'" :data-empty="!diff || undefined" data-test="card-tab-diff" @click="emit('select', 'diff')">
            <UIcon name="i-lucide-git-compare" /><span class="card-tab__label">{{ t("card.tabs.diff") }}</span><span v-if="diff != null" class="card-tab__count num">{{ diff }}</span>
          </button>
        </li>
        <li>
          <button id="card-tab-journal" type="button" role="tab" class="card-tab" :aria-selected="active === 'journal'" data-test="card-tab-journal" @click="emit('select', 'journal')">
            <UIcon name="i-lucide-scroll-text" /><span class="card-tab__label">{{ t("card.tabs.journal") }}</span><span class="card-tab__count num">{{ journal }}</span>
          </button>
        </li>
        <li>
          <button :id="`card-tab-${CARD_TIMELINE_TAB}`" type="button" role="tab" class="card-tab" :aria-selected="active === CARD_TIMELINE_TAB" data-test="card-tab-timeline" @click="emit('select', CARD_TIMELINE_TAB)">
            <UIcon name="i-lucide-chart-gantt" /><span class="card-tab__label">{{ t("card.tabs.timeline") }}</span>
          </button>
        </li>
      </ul>
    </div>
  </nav>
</template>
