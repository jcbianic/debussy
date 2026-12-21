<script setup lang="ts">
const props = defineProps<{ bars: readonly { key: string | number; label: string; value: number; text: string }[]; from: string; to: string; label: string; values?: boolean }>();
const top = computed(() => Math.max(0, ...props.bars.map((b) => b.value)));
const share = (v: number) => (top.value ? v / top.value : 0);
</script>

<template>
  <div class="bars">
    <ol class="bars__plot" role="img" :aria-label="label">
      <li v-for="b in bars" :key="b.key" class="bars__bar" :style="{ '--sk-bar': share(b.value) }" :title="`${b.label} : ${b.text}`" data-test="bar">
        <span v-if="values" class="bars__value num">{{ b.text }}</span>
        <span class="bars__track"><i class="bars__fill" /></span>
      </li>
    </ol>
    <div class="bars__axis"><span>{{ from }}</span><span>{{ to }}</span></div>
  </div>
</template>
