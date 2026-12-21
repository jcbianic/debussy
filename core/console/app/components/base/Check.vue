<script setup lang="ts">
defineOptions({ inheritAttrs: false });
const checked = defineModel<boolean>({ required: true });
</script>

<template>
  <label class="check"><input v-model="checked" type="checkbox" v-bind="$attrs"><slot /></label>
</template>
