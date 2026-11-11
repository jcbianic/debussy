<script setup lang="ts">
// Make cards of the board join the lane: the board's cards it does not hold (the brick's list, read when the dialog opens), each ticked, and
// one choice: take a card out of the other lane it is in (without it, the brick refuses such a card and says where it is). Several cards go in
// one gesture. Presenter: the page holds the choice (v-model:chosen, v-model:move) and sends it (useLaneCards).
import type { LaneCard } from "../../utils/lanes";

withDefaults(defineProps<{ candidates: Pick<LaneCard, "id" | "title" | "state">[]; busy: boolean; error: string; reading: boolean; unoffered?: number }>(), { unoffered: 0 });
const open = defineModel<boolean>("open", { required: true });
const chosen = defineModel<number[]>("chosen", { required: true });
const move = defineModel<boolean>("move", { required: true });
const tick = (id: number, on: boolean) => { chosen.value = on ? [...chosen.value, id] : chosen.value.filter((c) => c !== id); };
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Ajouter des cartes" trigger="Ajouter des cartes" submit="Ajouter" :busy="busy" :error="error" :ready="chosen.length > 0" data-test="lane-add" @submit="$emit('submit')">
    <p v-if="!candidates.length" class="lane-add__none" data-test="lane-add-none">{{ reading ? "Lecture des cartes du board…" : "Le board n'a pas d'autre carte à ajouter." }}</p>
    <ul v-else class="lane-add__cards">
      <li v-for="c in candidates" :key="c.id" data-test="lane-add-card">
        <BaseCheck :model-value="chosen.includes(c.id)" @update:model-value="(on) => tick(c.id, on)"><span class="num">n° {{ c.id }}</span> {{ c.title }} <small>{{ c.state }}</small></BaseCheck>
      </li>
    </ul>
    <p v-if="unoffered" class="lane-add__none" data-test="lane-add-more">{{ unoffered }} autre(s) carte(s) du board, plus anciennes, ne sont pas proposées.</p>
    <BaseCheck v-model="move" data-test="lane-add-move">Sortir de leur autre lane celles qui y sont</BaseCheck>
  </BaseFormDialog>
</template>
