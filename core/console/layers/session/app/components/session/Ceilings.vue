<script setup lang="ts">
// The ceilings on the runs at once, in the Sessions' rail: the cap, how many sessions may run together on this machine, where it comes
// from, a minus and a plus that set it one at a time within the bounds the view gives, and, when the Director set it here, a way back to
// the environment's. Presenter: it emits the cap asked; the page sets it (useSessionCeilings).
import type { Ceilings } from "../../utils/sessions";

const props = defineProps<{ ceilings: Ceilings; busy: boolean; error: string }>();
defineEmits<{ set: [cap: number]; reset: [] }>();
const SOURCES = { ledger: "réglé ici", env: "valeur de l'environnement", default: "valeur par défaut" } as const;
const source = computed(() => SOURCES[props.ceilings.cap_source]);
</script>

<template>
  <div class="sess-ceilings" data-test="ceilings">
    <div class="sess-ceilings__cap">
      <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" aria-label="Une session de moins à la fois" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="ceilings-less" @click="$emit('set', ceilings.cap - 1)" />
      <span class="num sess-ceilings__value" data-test="ceilings-cap">{{ ceilings.cap }}</span>
      <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" aria-label="Une session de plus à la fois" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="ceilings-more" @click="$emit('set', ceilings.cap + 1)" />
    </div>
    <p class="sess-ceilings__source" data-test="ceilings-source">sessions à la fois · {{ source }}</p>
    <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="ceilings-reset" @click="$emit('reset')">Remettre la valeur de l'environnement</UButton>
    <BaseNotice v-if="error" tone="bad" data-test="ceilings-error">{{ error }}</BaseNotice>
  </div>
</template>
