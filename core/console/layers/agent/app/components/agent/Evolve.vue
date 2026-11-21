<script setup lang="ts">
// « Faire évoluer ▾ » of an agent's page: the ways to change the agent, each with its help always shown: talk about it with the instance's
// steward (the crown, its icon across the console), or have it learn from its missions. It asks nothing of the brick itself: it emits, and the
// page opens the panel or the dialog. Presenter: the menu, open or shut, is its own.
const emit = defineEmits<{ discuss: []; learn: [] }>();
const open = ref(false);
// A choice closes the menu: the panel or the dialog opens over the page, and the menu left open would stay drawn above it.
const choose = (what: "discuss" | "learn") => { open.value = false; if (what === "discuss") emit("discuss"); else emit("learn"); };
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <UButton color="neutral" variant="outline" icon="i-lucide-sprout" trailing-icon="i-lucide-chevron-down" :label="$t('agent.evolve.label')" data-test="agent-evolve" />
    <template #content>
      <div class="agent-evolve" role="menu" :aria-label="$t('agent.evolve.menu')" data-test="agent-evolve-items">
        <button type="button" role="menuitem" class="agent-evolve__item" data-test="agent-evolve-discuss" @click="choose('discuss')">
          <UIcon name="i-lucide-crown" class="icon-s" />
          <span><b>{{ $t('agent.evolve.discuss') }}</b><small>{{ $t('agent.evolve.discussHint') }}</small></span>
        </button>
        <button type="button" role="menuitem" class="agent-evolve__item" data-test="agent-evolve-learn" @click="choose('learn')">
          <UIcon name="i-lucide-sparkles" class="icon-s" />
          <span><b>{{ $t('agent.evolve.learn') }}</b><small>{{ $t('agent.evolve.learnHint') }}</small></span>
        </button>
      </div>
    </template>
  </UPopover>
</template>
