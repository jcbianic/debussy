<script setup lang="ts">
// A form in a dialog: the button that opens it, the fields (default slot), the error, the button that sends it. The
// component's attributes go to the button that opens it; with no `trigger`, there is none (the page opens the dialog itself). It sends nothing itself: it emits `submit`.
defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ title: string; trigger?: string; triggerIcon?: string; submit: string; busy?: boolean; error?: string; ready?: boolean }>(),
  { trigger: "", triggerIcon: "i-lucide-plus", busy: false, error: "", ready: true });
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
        <UButton type="submit" :label="submit" :loading="busy" :disabled="!ready" />
      </form>
    </template>
  </UModal>
</template>
