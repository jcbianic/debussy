<script setup lang="ts">
// What the Relations view says of its centre when no exchange is chosen: its state, its runs, its cost, its sessions, and its exchanges
// in the order of the star (the one on top, then the right), each of them a button that opens it. It draws what it is given.
import type { CardRelationsRead } from "../../utils/cardRelations";

const props = defineProps<{ relations: CardRelationsRead; centre: string }>();
const emit = defineEmits<{ select: [key: string] }>();

const hues = computed(() => cardHues(props.relations));
const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
const me = computed(() => props.relations.parties.find((p) => p.key === props.centre));
const talks = computed(() => cardRelationsPartners(props.relations, props.centre).flatMap((key) => {
  const p = props.relations.parties.find((x) => x.key === key);
  return p ? [{ key, p, hue: cardPartyHue(p, hues.value), live: cardPartyState(p) === "running", ...cardExchangeCounts(props.relations, props.centre, key) }] : [];
}));
const runs = computed(() => {
  const all = me.value?.runs ?? [], first = all[0], last = all.at(-1);
  return `${t("card.relations.runs", { n: all.length })}${first ? ` · ${hour(first.started_at)}–${last?.ended_at ? hour(last.ended_at) : "…"}` : ""}`;
});
</script>

<template>
  <aside v-if="me" class="card-rel__summary" data-test="relations-summary" :aria-label="t('card.relations.summary')">
    <header class="card-rel__sumhead" :data-hue="cardPartyHue(me, hues)">
      <b>{{ me.name }}<template v-if="cardPartyPersona(me)"> · {{ cardPartyPersona(me) }}</template></b>
      <span>{{ t("card.relations.atCentre") }}</span>
    </header>
    <dl class="card-rel__facts">
      <dt>{{ t("card.relations.factState") }}</dt><dd data-test="summary-state">{{ CARD_STATE_WORD[cardPartyState(me)] ? tongue.label(CARD_STATE_WORD[cardPartyState(me)]!) : "—" }}</dd>
      <dt>{{ t("card.relations.factRuns") }}</dt><dd data-test="summary-runs">{{ runs }}</dd>
      <dt>{{ t("card.relations.factCost") }}</dt><dd data-test="summary-cost">{{ usd(me.cost_usd) }}</dd>
      <dt>{{ t("card.relations.factSessions") }}</dt><dd data-test="summary-sessions">{{ me.sessions }}</dd>
    </dl>
    <h3 class="card-rel__sumtitle">{{ t("card.relations.exchanges", { n: talks.length }) }}</h3>
    <p v-if="!talks.length" class="card-rel__none" data-test="summary-none">{{ t("card.relations.noExchange") }}</p>
    <ul v-else class="card-rel__talks">
      <li v-for="talk in talks" :key="talk.key">
        <button type="button" :data-hue="talk.hue" data-test="summary-exchange" :data-key="talk.key" @click="emit('select', talk.key)">
          <b><template v-if="talk.p.entered">{{ talk.p.entered }}. </template>{{ talk.p.name }}<small v-if="cardPartyPersona(talk.p)"> · {{ cardPartyPersona(talk.p) }}</small></b>
          <span>{{ talk.live ? "● " : "" }}↓{{ talk.down }} ↑{{ talk.up }}</span>
        </button>
      </li>
    </ul>
    <p class="card-rel__hint" data-test="relations-hint">{{ t("card.relations.hint") }}</p>
  </aside>
</template>
