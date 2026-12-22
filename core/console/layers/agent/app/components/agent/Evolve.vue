<script setup lang="ts">
defineProps<{ ask: boolean }>();
const emit = defineEmits<{ ask: []; learn: [] }>();
const open = ref(false);
const choose = (what: "ask" | "learn") => { open.value = false; if (what === "ask") emit("ask"); else emit("learn"); };
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <UButton color="neutral" variant="outline" icon="i-lucide-sprout" trailing-icon="i-lucide-chevron-down" :label="$t('agent.evolve.label')" data-test="agent-evolve" />
    <template #content>
      <div class="agent-evolve" role="menu" :aria-label="$t('agent.evolve.menu')" data-test="agent-evolve-items">
        <button v-if="ask" type="button" role="menuitem" class="agent-evolve__item" data-test="agent-evolve-ask" @click="choose('ask')">
          <UIcon name="i-lucide-sprout" class="icon-s" />
          <span><b>{{ $t('agent.evolve.ask') }}</b><small>{{ $t('agent.evolve.askHint') }}</small></span>
        </button>
        <button type="button" role="menuitem" class="agent-evolve__item" data-test="agent-evolve-learn" @click="choose('learn')">
          <UIcon name="i-lucide-sparkles" class="icon-s" />
          <span><b>{{ $t('agent.evolve.learn') }}</b><small>{{ $t('agent.evolve.learnHint') }}</small></span>
        </button>
      </div>
    </template>
  </UPopover>
</template>
