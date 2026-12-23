<script setup lang="ts">
import type { BoardLot } from "../../utils/boardLots";

// The conversation of a lot's steward beside the board (card 637): the lot's name and state, its page, and the region of its page, one per lot.
// Docked, Escape is answered here and not by a command, which would take it from the board's menus (a drawer has its own); a list of mentions takes it first.
// Escape is heard from inside only: the docked panel takes the focus whenever it would be left outside (opened on a lot with no field, a step, Reopen), and the field takes it from there.
// `autofocus` serves once: the conversation draws its field again when it arrives, which would take the focus back from wherever the Director went.
const props = defineProps<{ board: string; name: string; state?: BoardLot["state"]; docked: boolean; autofocus?: boolean; opener?: string }>();
const open = defineModel<boolean>("open", { required: true });
const { t } = useI18n();
const label = useLabel();
const root = useTemplateRef<HTMLElement>("root");
const taken = ref(false);
watch([root, () => props.name], () => { taken.value = false; });
watch([root, () => props.name, () => props.state], () => {
  if (props.docked && !root.value?.contains(document.activeElement)) root.value?.focus({ preventScroll: true });
}, { flush: "post" });
const took = (e: FocusEvent) => { if ((e.target as HTMLElement).tagName === "TEXTAREA") taken.value = true; };
const escape = (e: KeyboardEvent) => { if (props.docked && !e.defaultPrevented) { e.preventDefault(); open.value = false; } };
</script>

<template>
  <BoardStewardFrame v-model:open="open" :title="t('board.lotTalk.panel', { name })" :docked="docked" :opener="opener">
    <template #default="{ close }">
      <div ref="root" class="lot-panel" tabindex="-1" data-test="lot-panel" @keydown.esc="escape" @focusin="took">
        <header class="lot-panel__head" data-test="lot-panel-head">
          <b class="lot-panel__name">{{ name }}</b>
          <BasePill :tone="!state || state === 'open' ? 'ok' : 'neutral'" outline>{{ boardLotWord(state ?? 'open', { label }) }}</BasePill>
          <NuxtLink :to="boardLotPath(board, name)" class="lot-panel__page" :aria-label="t('board.lotTalk.page')" :title="t('board.lotTalk.page')" data-test="lot-panel-page"><UIcon name="i-lucide-arrow-up-right" class="icon-s" /></NuxtLink>
          <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('board.lotTalk.close')" :title="t('board.lotTalk.close')" data-test="lot-panel-close" @click="close" />
        </header>
        <BoardLotTalkRegion :key="name" :board="board" :lot="name" :autofocus="autofocus && !taken" />
      </div>
    </template>
  </BoardStewardFrame>
</template>
