<script setup lang="ts">
// Une case à cocher et son libellé (slot). Les attributs du composant vont à la case.
defineOptions({ inheritAttrs: false });
const checked = defineModel<boolean>({ required: true });
</script>

<template>
  <label class="check"><input v-model="checked" type="checkbox" v-bind="$attrs"><slot /></label>
</template>
