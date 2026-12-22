<script setup lang="ts">
// The conversation of a lot's steward beside the board (card 637): the lot's name and state, its page, and the region of its page, one per lot.
// Docked, Escape is answered here and not by a command, which would take it from the board's menus (a drawer has its own); a list of mentions takes it first.
// The panel takes the focus itself (`tabindex`), so a step with `[` or `]` leaves Escape within reach.
const props = defineProps<{ board: string; name: string; landed: boolean; docked: boolean; autofocus?: boolean; opener?: string }>();
const open = defineModel<boolean>("open", { required: true });
const { t } = useI18n();
const escape = (e: KeyboardEvent) => { if (props.docked && !e.defaultPrevented) { e.preventDefault(); open.value = false; } };
</script>

<template>
  <BoardStewardFrame v-model:open="open" :title="t('board.lotTalk.panel', { name })" :docked="docked" :opener="opener">
    <template #default="{ close }">
      <div class="lot-panel" tabindex="-1" data-test="lot-panel" @keydown.esc="escape">
        <header class="lot-panel__head" data-test="lot-panel-head">
          <b class="lot-panel__name">{{ name }}</b>
          <BasePill :tone="landed ? 'neutral' : 'ok'" outline>{{ landed ? t('board.lots.state.landed') : t('board.lots.state.open') }}</BasePill>
          <NuxtLink :to="boardLotPath(board, name)" class="lot-panel__page" :aria-label="t('board.lotTalk.page')" :title="t('board.lotTalk.page')" data-test="lot-panel-page"><UIcon name="i-lucide-arrow-up-right" class="icon-s" /></NuxtLink>
          <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('board.lotTalk.close')" :title="t('board.lotTalk.close')" data-test="lot-panel-close" @click="close" />
        </header>
        <BoardLotTalkRegion :key="name" :board="board" :lot="name" :autofocus="autofocus" />
      </div>
    </template>
  </BoardStewardFrame>
</template>
