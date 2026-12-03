<script setup lang="ts">
// The banner of the verdict (card 309): the contract's rows counted by state, then the findings off contract, each by an icon and a word; a zero is left out. Contested and without proof
// take the alert tone, off contract stays neutral. It draws the count it is given (`card.contract` computed it).
import type { CardContract } from "../../utils/cards";

const props = defineProps<{ tally: CardContract["tally"] }>();
const STATES = [
  { state: "verified", label: tk("card.tally.verified"), icon: "i-lucide-circle-check" },
  { state: "to_see", label: tk("card.tally.to_see"), icon: "i-lucide-eye" },
  { state: "contested", label: tk("card.tally.contested"), icon: "i-lucide-message-square-warning", tone: "alert" },
  { state: "unproven", label: tk("card.tally.unproven"), icon: "i-lucide-circle-help", tone: "alert" },
  { state: "unmeasured", label: tk("card.tally.unmeasured"), icon: "i-lucide-circle-dashed" },
  { state: "promised", label: tk("card.tally.promised"), icon: "i-lucide-circle-dot" },
  { state: "off", label: tk("card.tally.off"), icon: "i-lucide-square-dashed", tone: "neutral" },
] as const;
const shown = computed(() => STATES.filter((s) => (props.tally[s.state] ?? 0) > 0));
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <p v-if="shown.length" class="card-tally" data-test="card-tally">
    <b>{{ t("card.tally.label") }} :</b>
    <span v-for="s in shown" :key="s.state" class="card-tally__item" :data-state="s.state" :data-tone="'tone' in s ? s.tone : undefined" data-test="card-tally-item">
      <UIcon :name="s.icon" class="icon-s" /> {{ tongue.label(s.label, { n: tally[s.state] ?? 0 }) }}
    </span>
  </p>
</template>
