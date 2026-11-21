<script setup lang="ts">
// The queue of a steward: the cards at work, those to tell (with their due time) and those handled with their outcome; a row leads to its card.
// A keeper chosen shows only its own, said once with a way to let it go. Presenter: the page filters through the brick's view.
import type { BoardQueueRow } from "../../utils/boardStewards";

defineProps<{ board: string; queue: { current: BoardQueueRow[]; upcoming: BoardQueueRow[]; handled: BoardQueueRow[] }; keeper: string; held: boolean }>();
defineEmits<{ unfilter: [] }>();
</script>

<template>
  <section class="steward-line" data-test="steward-line">
    <p class="steward-section"><span class="steward-label">Sa file</span>
      <span v-if="keeper" class="steward-filter" data-test="steward-filter">{{ keeper }}<button type="button" aria-label="Tout montrer" data-test="steward-unfilter" @click="$emit('unfilter')"><UIcon name="i-lucide-x" class="icon-s" /></button></span>
    </p>
    <template v-for="g in [
      { id: 'current', title: 'En cours', rows: queue.current, none: keeper ? 'Rien en cours pour ce gardien.' : 'Rien en cours.' },
      { id: 'upcoming', title: held ? 'À venir · retenues' : 'À venir', rows: queue.upcoming, none: keeper ? 'Les cartes à dire n\'ont pas encore de gardien.' : 'Rien à venir connu : la prochaine entrée.' },
      { id: 'handled', title: 'Traitées', rows: queue.handled, none: 'Aucune carte traitée encore.' },
    ]" :key="g.id">
      <p class="steward-group"><span class="steward-label">{{ g.title }}</span><span class="num">{{ g.rows.length }}</span></p>
      <ul class="steward-rows" :data-test="`steward-${g.id}`">
        <li v-for="r in g.rows" :key="`${r.card}-${r.label}`">
          <NuxtLink :to="cardPath({ id: r.card })" class="steward-row">
            <span class="steward-row__n num">n° {{ r.card }}</span>
            <span class="steward-row__text"><span>{{ r.title }}</span><small v-if="r.sub">{{ r.sub }}</small></span>
            <BasePill :tone="r.tone" :outline="r.outline">{{ r.label }}</BasePill>
          </NuxtLink>
        </li>
        <li v-if="!g.rows.length" class="steward-none">{{ g.none }}</li>
      </ul>
    </template>
  </section>
</template>
