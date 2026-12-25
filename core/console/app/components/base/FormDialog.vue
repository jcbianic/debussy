<script setup lang="ts">
defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ title: string; trigger?: string; triggerIcon?: string; submit: string; submitIcon?: string; busy?: boolean; error?: string; ready?: boolean }>(),
  { trigger: "", triggerIcon: "i-lucide-plus", submitIcon: undefined, busy: false, error: "", ready: true });
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ submit: [] }>();
</script>

<template>
  <UModal v-model:open="open" :title="title">
    <UButton v-if="trigger" :icon="triggerIcon" :label="trigger" v-bind="$attrs" />
    <template #body>
      <form class="form-stack" @submit.prevent="$emit('submit')">
        <slot />
        <UAlert v-if="error" color="error" variant="subtle" :title="error" />
        <UButton type="submit" :label="submit" :icon="submitIcon" :loading="busy" :disabled="!ready" :color="ready ? 'primary' : 'neutral'" :variant="ready ? 'solid' : 'outline'" />
      </form>
    </template>
  </UModal>
</template>
