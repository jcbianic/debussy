<script setup lang="ts">
// a fact may lead somewhere (`to`), say its raw value in a tooltip (`title`), and give an id to copy, never read (`id`)
defineProps<{ facts: readonly { label: string; value: string | number; mono?: boolean; tone?: "warn"; to?: string; title?: string; id?: string }[] }>();
defineEmits<{ copy: [id: string] }>();
</script>

<template>
  <dl class="facts">
    <template v-for="f in facts" :key="f.label">
      <dt>{{ f.label }}</dt>
      <dd :class="{ mono: f.mono }" :data-tone="f.tone" :title="f.title || undefined"><NuxtLink v-if="f.to" :to="f.to" class="facts__link">{{ f.value }}</NuxtLink><template v-else>{{ f.value === "" ? "—" : f.value }}</template><BaseCopyId v-if="f.id" :id="f.id" @copy="(id) => $emit('copy', id)" /></dd>
    </template>
  </dl>
</template>
