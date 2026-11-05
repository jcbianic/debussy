<script setup lang="ts">
// La barre du filtre du kanban (SUP-16) : le superviseur choisi (un ✕ le relâche), ce que le filtre garde et ce qu'il masque, et
// « Masquer les autres / Griser ». Le Board Master tient tout le board : aucun filtre, la barre le dit.
defineProps<{ sup: string; summary: string | null; gray: boolean }>();
defineEmits<{ clear: []; gray: [on: boolean] }>();
</script>

<template>
  <div class="filter" role="status" data-testid="board-filter">
    <UIcon name="i-lucide-filter" class="size-4 fn" />
    <template v-if="sup === 'boardmaster'">
      <span>Le Board Master tient <b>tout le board</b> : aucun filtre.</span>
    </template>
    <template v-else>
      <span class="chip"><span class="mono">{{ sup }}</span><button type="button" class="x" :aria-label="`Retirer le filtre ${sup}`" title="Board complet" @click="$emit('clear')"><UIcon name="i-lucide-x" class="size-3.5" /></button></span>
      <span class="sum">{{ summary }}</span>
      <div class="seg" role="group" aria-label="Les autres cartes">
        <button type="button" :aria-pressed="!gray" @click="$emit('gray', false)">Masquer les autres</button>
        <button type="button" :aria-pressed="gray" @click="$emit('gray', true)">Griser</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.filter { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; padding: 7px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-accent) 9%, var(--sk-sunk)); font-size: 13px; color: var(--sk-ink2); }
.filter b { color: var(--sk-ink); }
.fn { flex: none; color: var(--sk-accent); }
.chip { display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px 2px 10px; border-radius: 99px; background: var(--sk-accent); color: var(--sk-on-accent, #fff); font: 600 12.5px var(--sk-font-mono); }
.x { display: grid; place-items: center; width: 20px; height: 20px; border: 0; border-radius: 99px; background: color-mix(in oklab, #fff 22%, transparent); color: inherit; cursor: pointer; }
.x:hover { background: color-mix(in oklab, #fff 40%, transparent); }
.sum { flex: 1 1 220px; min-width: 0; }
.seg { display: inline-flex; padding: 2px; border-radius: var(--sk-radius); background: var(--sk-sunk); margin-left: auto; }
.seg button { padding: 4px 10px; border: 0; border-radius: calc(var(--sk-radius) - 1px); background: none; color: var(--sk-ink2); font: 500 12.5px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.seg button[aria-pressed="true"] { background: var(--sk-raised); color: var(--sk-ink); font-weight: 600; box-shadow: 0 1px 2px rgb(0 0 0 / .15); }
</style>
