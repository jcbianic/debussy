<script setup lang="ts">
// The pieces of the verdict a card awaits, in a row above its panel: one chip per type the decision is taken on (its count), the open
// one marked; a click asks for its tab. The page chooses them (`cardVerdictPieces`) and says which tab is open.
const { t } = useI18n();
defineProps<{ pieces: readonly { type: string; label: string; count: number }[]; active: string }>();
const emit = defineEmits<{ select: [type: string] }>();
</script>

<template>
  <nav class="card-pieces" :aria-label="t('card.pieces.label')" data-test="card-pieces">
    <span class="card-pieces__label">{{ t("card.pieces.label") }}</span>
    <button
      v-for="p in pieces" :key="p.type" type="button" class="card-piece" :aria-current="active === p.type || undefined"
      :data-test="`card-piece-${p.type}`" @click="emit('select', p.type)"
    >
      <UIcon name="i-lucide-gavel" /><span>{{ p.label }}</span><span class="num card-piece__count">{{ p.count }}</span>
    </button>
  </nav>
</template>
