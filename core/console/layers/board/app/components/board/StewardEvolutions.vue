<script setup lang="ts">
// The requests for an evolution that came from this board and are still open (ADR 0101), one row each in the steward panel's side column, beside its
// conversations: the card's number, its title, its state and its handler; the one shown is marked; « Demander » begins a new request. Presenter: the
// page reads the requests (useBoardEvolution) and shows the conversation of the one picked.
type Request = { id: number; title: string; state: string };

const props = defineProps<{ requests: Request[]; activity: Record<number, { handler_name: string } | undefined>; selected: number; asking: boolean }>();
defineEmits<{ pick: [card: Request]; ask: [] }>();
const { t } = useI18n();
const handler = (id: number) => props.activity[id]?.handler_name ?? "";
</script>

<template>
  <section class="board-evolutions" :aria-label="t('board.evolutions.label')" data-test="evolutions">
    <div class="board-evolutions__head">
      <UIcon name="i-lucide-sprout" class="icon-s" />
      <span class="board-evolutions__title">{{ t('board.evolutions.title') }}</span>
      <span class="board-evolutions__count num" data-test="evolutions-count">{{ requests.length }}</span>
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('board.evolutions.ask')" :aria-current="asking ? 'true' : undefined" :title="t('board.evolutions.askTitle')" data-test="evolution-ask" @click="$emit('ask')" />
    </div>
    <ul v-if="requests.length" class="board-talks__list">
      <li v-for="c in requests" :key="c.id" class="board-talks__row" data-test="evolution-row" :aria-current="c.id === selected ? 'true' : undefined">
        <button type="button" class="board-talks__pick" :title="t('board.evolutions.open', { n: c.id })" data-test="evolution-pick" @click="$emit('pick', c)">
          <span class="board-talks__title"><span class="num">{{ c.id }}</span> {{ c.title }}</span>
          <span class="board-talks__facts"><span class="board-evolutions__state">{{ c.state }}</span><span v-if="handler(c.id)">{{ handler(c.id) }}</span></span>
        </button>
      </li>
    </ul>
    <p v-else class="board-evolutions__none">{{ t('board.evolutions.none') }}</p>
  </section>
</template>
