<script setup lang="ts">
const props = defineProps<{ bars: readonly { key: string | number; label: string; value: number; text: string }[]; from?: string; to?: string; label: string; values?: boolean }>();
const top = computed(() => Math.max(0, ...props.bars.map((b) => b.value)));
const sum = computed(() => props.bars.reduce((n, b) => n + b.value, 0));
/** Under this part of the whole a bar has no room to write its value: its title says it. */
const WRITTEN = 0.05;
const written = (v: number) => !!props.values && v > 0 && v / sum.value >= WRITTEN;
const share = (v: number) => (top.value ? v / top.value : 0);
</script>

<template>
  <div class="bars">
    <ol class="bars__plot" role="img" :aria-label="label">
      <li v-for="b in bars" :key="b.key" class="bars__bar" :style="{ '--sk-bar': share(b.value) }" :title="`${b.label} : ${b.text}`" data-test="bar">
        <span v-if="written(b.value)" class="bars__value num">{{ b.text }}</span>
        <span class="bars__track"><i class="bars__fill" /></span>
      </li>
    </ol>
    <div v-if="from || to" class="bars__axis"><span>{{ from }}</span><span>{{ to }}</span></div>
  </div>
</template>
