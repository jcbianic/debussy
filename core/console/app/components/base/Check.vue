<script setup lang="ts">
// A checkbox and its label (slot). The component's attributes go to the box.
defineOptions({ inheritAttrs: false });
const checked = defineModel<boolean>({ required: true });
</script>

<template>
  <label class="check"><input v-model="checked" type="checkbox" v-bind="$attrs"><slot /></label>
</template>
