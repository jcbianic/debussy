<script setup lang="ts">
// What the Relations view says of its centre when no exchange is chosen: its state, its runs, its cost, its sessions, and its exchanges
// in the order of the star (the one on top, then the right), each of them a button that opens it. It draws what it is given.
import type { CardRelationsRead } from "../../utils/cardRelations";

const props = defineProps<{ relations: CardRelationsRead; centre: string }>();
const emit = defineEmits<{ select: [key: string] }>();

const hues = computed(() => cardHues(props.relations));
const { hour } = useFormat();
const me = computed(() => props.relations.parties.find((p) => p.key === props.centre));
const talks = computed(() => cardRelationsPartners(props.relations, props.centre).flatMap((key) => {
  const p = props.relations.parties.find((x) => x.key === key);
  return p ? [{ key, p, hue: cardPartyHue(p, hues.value), live: cardPartyState(p) === "running", ...cardExchangeCounts(props.relations, props.centre, key) }] : [];
}));
const runs = computed(() => {
  const all = me.value?.runs ?? [], first = all[0], last = all.at(-1);
  return `${all.length} run${all.length > 1 ? "s" : ""}${first ? ` · ${hour(first.started_at)}–${last?.ended_at ? hour(last.ended_at) : "…"}` : ""}`;
});
</script>

<template>
  <aside v-if="me" class="card-rel__summary" data-test="relations-summary" aria-label="Le résumé de l'agent au centre">
    <header class="card-rel__sumhead" :data-hue="cardPartyHue(me, hues)">
      <b>{{ me.name }}<template v-if="cardPartyPersona(me)"> · {{ cardPartyPersona(me) }}</template></b>
      <span>au centre</span>
    </header>
    <dl class="card-rel__facts">
      <dt>État</dt><dd data-test="summary-state">{{ CARD_STATE_WORD[cardPartyState(me)] ?? "—" }}</dd>
      <dt>Runs</dt><dd data-test="summary-runs">{{ runs }}</dd>
      <dt>Coût</dt><dd data-test="summary-cost">{{ usd(me.cost_usd) }}</dd>
      <dt>Sessions</dt><dd data-test="summary-sessions">{{ me.sessions }}</dd>
    </dl>
    <h3 class="card-rel__sumtitle">Ses échanges, dans l'ordre ({{ talks.length }})</h3>
    <p v-if="!talks.length" class="card-rel__none" data-test="summary-none">Aucun échange pour l'instant.</p>
    <ul v-else class="card-rel__talks">
      <li v-for="t in talks" :key="t.key">
        <button type="button" :data-hue="t.hue" data-test="summary-exchange" :data-key="t.key" @click="emit('select', t.key)">
          <b><template v-if="t.p.entered">{{ t.p.entered }}. </template>{{ t.p.name }}<small v-if="cardPartyPersona(t.p)"> · {{ cardPartyPersona(t.p) }}</small></b>
          <span>{{ t.live ? "● " : "" }}↓{{ t.down }} ↑{{ t.up }}</span>
        </button>
      </li>
    </ul>
    <p class="card-rel__hint" data-test="relations-hint">Un clic sur une bulle ou sur un trait ouvre l'échange, mot pour mot.</p>
  </aside>
</template>
