<script setup lang="ts">
// A card's contract as a matrix: a row per criterion (its identifier and its title, in the order of its framing), a column per proof (Test, Capture, Structure). A proof the framing
// promises is an empty cell with an icon and the word « promis »; one it does not promise is a dash, no word. It draws the view it is given and computes nothing (card.contract did).
import type { CardContract } from "../../utils/cards";

const props = defineProps<{ contract: CardContract; card: string }>();
const cellOf = (row: CardContract["rows"][number], proof: string) => row.cells.find((c) => c.proof === proof);
const planned = computed(() => props.contract.promise !== null);
const reviewed = computed(() => props.contract.rows.some((r) => r.findings.length > 0));
const { t } = useI18n();
const tongue = useTongue();
const PROOFS = [
  { proof: "test", icon: "i-lucide-flask-conical", label: tk("card.contract.test") },
  { proof: "capture", icon: "i-lucide-camera", label: tk("card.contract.capture") },
  { proof: "structure", icon: "i-lucide-blocks", label: tk("card.contract.structure") },
] as const;
</script>

<template>
  <table class="card-contract" data-test="card-contract">
    <thead>
      <tr>
        <th scope="col">{{ t("card.contract.criterion") }}</th>
        <th v-for="p in PROOFS" :key="p.proof" scope="col" data-test="card-contract-head"><UIcon :name="p.icon" class="icon-s" /> {{ tongue.label(p.label) }}</th>
        <th v-if="reviewed" scope="col" data-test="card-contract-head"><UIcon name="i-lucide-message-square-warning" class="icon-s" /> {{ t("card.contract.review") }}</th>
        <th v-if="planned" scope="col" data-test="card-contract-head">{{ t("card.contract.ticket") }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in contract.rows" :key="r.id" data-test="card-contract-row" :data-criterion="r.id" :data-contested="r.findings.length ? 'true' : undefined">
        <th scope="row"><b class="num">{{ r.id }}</b> <span data-test="card-contract-text">{{ r.text }}</span></th>
        <template v-for="p in PROOFS" :key="p.proof">
          <td v-if="cellOf(r, p.proof)" class="card-contract__cell" :data-state="cellOf(r, p.proof)!.state" :data-tone="cellOf(r, p.proof)!.state === 'unproven' ? 'alert' : undefined" :data-test="`card-contract-cell-${p.proof}`">
            <CardContractProof v-if="cellOf(r, p.proof)!.state !== 'promised'" :cell="cellOf(r, p.proof)!" :card="card" :commit="contract.commit" />
            <template v-else><UIcon :name="p.icon" class="icon-s" /> {{ t("card.contract.promised") }}</template>
          </td>
          <td v-else class="card-contract__cell" data-state="none" :data-test="`card-contract-cell-${p.proof}`" :aria-label="t('card.contract.notPromised')">–</td>
        </template>
        <template v-if="reviewed">
          <td v-if="r.findings.length" class="card-contract__cell" data-state="contested" data-tone="alert" data-test="card-contract-cell-review">
            <UIcon name="i-lucide-message-square-warning" class="icon-s" /> <span data-test="card-contract-state">{{ t("card.contract.contested") }}</span>
            <ul class="card-contract__detail">
              <li v-for="f in r.findings" :key="f.id"><NuxtLink :to="cardFindingPath(Number(card), f)" data-test="card-contract-finding">{{ f.id }}</NuxtLink> {{ f.text }}</li>
            </ul>
          </td>
          <td v-else class="card-contract__cell" data-state="none" data-test="card-contract-cell-review">–</td>
        </template>
        <td v-if="planned" class="card-contract__tickets" data-test="card-contract-tickets">{{ r.tickets.length ? r.tickets.join(", ") : "–" }}</td>
      </tr>
    </tbody>
  </table>
  <p v-if="contract.off.length" class="card-contract__outside" data-tone="neutral" data-test="card-contract-off">
    <b>{{ t("card.contract.offContract", { n: contract.off.length }) }}</b>
    <NuxtLink v-for="f in contract.off" :key="f.id" :to="cardFindingPath(Number(card), f)" class="card-contract__outside-item" data-test="card-contract-off-item">{{ f.id }} {{ f.text }}</NuxtLink>
  </p>
  <p v-if="contract.outside.length" class="card-contract__outside" data-tone="neutral" data-test="card-contract-outside">
    <b>{{ t("card.contract.outside") }}</b>
    <span v-for="o in contract.outside" :key="`${o.kind}-${o.name}`" class="card-contract__outside-item" data-test="card-contract-outside-item">
      {{ [o.name, ...(o.files ? [t("card.contract.files", { n: o.files })] : []), ...o.names].join(" · ") }}
    </span>
  </p>
  <p v-if="contract.promise" class="card-contract__promise" data-test="card-contract-promise">
    {{ t("card.contract.promise", { tickets: t("card.contract.tickets", { n: contract.tickets }), bricks: t("card.contract.bricks", { n: contract.promise.bricks }), edges: t("card.contract.edges", { n: contract.promise.edges }), interfaces: t("card.contract.interfaces", { n: contract.promise.interfaces }) }) }}
  </p>
</template>
