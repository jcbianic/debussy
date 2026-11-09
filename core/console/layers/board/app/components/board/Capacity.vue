<script setup lang="ts">
// A board's capacity, how many of its cards work at once, on the board itself: a square per place (a card at work, ringed when it awaits
// the Director; a free place, empty) and what waits, then, opened, the lever that sets it, 0 for no limit. A value moved is previewed
// before it is set, from the numbers the brick gave for it: what would start, what stays beyond. Presenter: the page holds the lever's
// value (v-model:draft), asks for the preview and sets the capacity (useBoard).
import type { BoardPreview, BoardTurns } from "../../utils/boards";

const props = defineProps<{ turns: BoardTurns; awaiting: number[]; preview: BoardPreview | null; busy: boolean; failure: string }>();
const draft = defineModel<number>("draft", { required: true });
defineEmits<{ save: [] }>();
const free = computed(() => Math.max(0, props.turns.capacity - props.turns.active.length));
const changed = computed(() => draft.value !== props.turns.capacity);
</script>

<template>
  <UPopover>
    <button type="button" class="board-capacity" aria-label="Capacité du board" data-test="board-capacity">
      <span class="board-capacity__slots" role="list" aria-label="Places du board">
        <span v-for="id in turns.active" :key="id" class="board-capacity__slot" role="listitem" :data-awaits="awaiting.includes(id) || undefined" :aria-label="`Carte ${id}`" data-test="board-capacity-slot" />
        <span v-for="n in free" :key="`free-${n}`" class="board-capacity__slot" role="listitem" data-free aria-label="Place libre" data-test="board-capacity-free" />
      </span>
      <span class="num" data-test="board-capacity-text">{{ boardCapacityText(turns) }}</span>
    </button>
    <template #content>
      <form class="board-lever" data-test="board-lever" @submit.prevent="$emit('save')">
        <p class="board-lever__title"><b>Capacité</b><small>cartes actives en même temps · 0 : aucune limite</small></p>
        <div class="board-lever__row">
          <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="sm" aria-label="Une de moins" :disabled="draft <= 0" data-test="board-lever-less" @click="draft = draft - 1" />
          <b class="num board-lever__value" data-test="board-lever-value">{{ draft }}</b>
          <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="sm" aria-label="Une de plus" :disabled="draft >= 99" data-test="board-lever-more" @click="draft = draft + 1" />
        </div>
        <p v-if="changed && preview" class="board-lever__preview" data-test="board-lever-preview">{{ boardPreviewText(preview) }}</p>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-lever-error">{{ failure }}</BaseNotice>
        <UButton type="submit" size="sm" label="Appliquer" :loading="busy" :disabled="!changed" data-test="board-lever-save" />
      </form>
    </template>
  </UPopover>
</template>
