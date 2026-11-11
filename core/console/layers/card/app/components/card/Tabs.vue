<script setup lang="ts">
// A card's tabs, by category: its types of artifact as its board files them (a count each, a dot when a decision awaits on it or a
// question is open, a mark when the Director asked for it: how, deposited or not), then, as Observabilité, what every card has: its talk with its orchestrator, its diff (the files its sessions changed), its journal and its timeline (the journal told
// as time). The page says which is open; a click asks for another.
import type { CardDemand, CardGroup } from "../../utils/cards";

withDefaults(defineProps<{ groups: readonly CardGroup[]; active: string; journal: number; diff?: number | null; live?: boolean; unread?: boolean; demands?: readonly CardDemand[] }>(), { diff: null, live: false, unread: false, demands: () => [] });
const TAB_ICONS: Record<string, string> = { questionnaire: "i-lucide-list-checks", link: "i-lucide-link" };
const emit = defineEmits<{ select: [id: string] }>();
</script>

<template>
  <nav class="card-tabs" aria-label="Vues de la carte" data-test="card-tabs">
    <div class="card-tabs__group card-tabs__group--talk">
      <p class="card-tabs__label">Orchestrateur</p>
      <ul role="tablist">
        <li>
          <button type="button" role="tab" class="card-tab card-tab--talk" :aria-selected="active === CARD_TALK_TAB" data-test="card-tab-talk" @click="emit('select', CARD_TALK_TAB)">
            <UIcon name="i-lucide-messages-square" /><span class="card-tab__label">Échange</span><span v-if="live" class="card-tab__live" title="L'orchestrateur travaille" /><span v-if="unread && active !== CARD_TALK_TAB" class="card-tab__dot" title="Un message de l'orchestrateur n'est pas lu" data-test="card-talk-unread" />
          </button>
        </li>
      </ul>
    </div>
    <div v-for="(g, i) in groups" :key="g.label || i" class="card-tabs__group">
      <p class="card-tabs__label">{{ g.label || "Artefacts" }}</p>
      <ul role="tablist">
        <li v-for="t in g.types" :key="t.type">
          <button
            type="button" role="tab" class="card-tab" :aria-selected="active === t.type" :data-empty="!t.count || undefined"
            :title="t.description || undefined" :data-test="`card-tab-${t.type}`" @click="emit('select', t.type)"
          >
            <UIcon :name="TAB_ICONS[t.form] ?? 'i-lucide-file-text'" />
            <span class="card-tab__label">{{ t.label }}</span>
            <span v-if="cardDemandMark(demands, t.type)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(demands, t.type)" :title="cardDemandMark(demands, t.type)" :data-missing="demands.some((d) => d.type === t.type && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span>
            <span v-if="t.awaited || t.open" class="card-tab__dot" :title="t.awaited ? 'Une décision attend' : `${t.open} question(s) ouverte(s)`" />
            <span class="card-tab__count num" :data-test="`card-tab-count-${t.type}`">{{ t.form === "questionnaire" ? `${t.answered}/${t.questions}` : t.count }}</span>
          </button>
        </li>
      </ul>
    </div>
    <div class="card-tabs__group">
      <p class="card-tabs__label">Observabilité</p>
      <ul role="tablist">
        <li>
          <button type="button" role="tab" class="card-tab" :aria-selected="active === 'diff'" :data-empty="!diff || undefined" data-test="card-tab-diff" @click="emit('select', 'diff')">
            <UIcon name="i-lucide-git-compare" /><span class="card-tab__label">Diff</span><span v-if="diff != null" class="card-tab__count num">{{ diff }}</span>
          </button>
        </li>
        <li>
          <button type="button" role="tab" class="card-tab" :aria-selected="active === 'journal'" data-test="card-tab-journal" @click="emit('select', 'journal')">
            <UIcon name="i-lucide-scroll-text" /><span class="card-tab__label">Journal</span><span class="card-tab__count num">{{ journal }}</span>
          </button>
        </li>
        <li>
          <button type="button" role="tab" class="card-tab" :aria-selected="active === CARD_TIMELINE_TAB" data-test="card-tab-timeline" @click="emit('select', CARD_TIMELINE_TAB)">
            <UIcon name="i-lucide-chart-gantt" /><span class="card-tab__label">Chronologie</span>
          </button>
        </li>
      </ul>
    </div>
  </nav>
</template>
