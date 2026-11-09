<script setup lang="ts">
// Write and send: a text area, the last send's error, the button. The component's attributes go to the text area. `optional`: the
// text may be empty (the button still sends).
defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; rows?: number; optional?: boolean }>(),
  { placeholder: "", busy: false, failure: "", label: "Envoyer", icon: "i-lucide-send", rows: 3, optional: false });
const text = defineModel<string>({ required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <form class="form-stack form-stack--start" @submit.prevent="$emit('submit')">
    <UTextarea v-model="text" class="field-wide" :rows="rows" :placeholder="placeholder" v-bind="$attrs" />
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <UButton type="submit" :label="label" :icon="icon" :loading="busy" :disabled="!optional && !text.trim()" />
  </form>
</template>
