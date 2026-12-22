<script setup lang="ts">
import type { ComposerSurface } from "~/utils/reword";

defineProps<{
  composer?: { surface: ComposerSurface; dataTest: string; about?: string; label?: string; placeholder?: string; files?: boolean; autofocus?: boolean };
  live: boolean; busy: boolean; failure: string;
}>();
const text = defineModel<string>({ required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseComposer v-if="composer" v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="busy" :failure="failure" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" :autofocus="composer.autofocus || undefined" @submit="$emit('submit')" />
  <SessionComposer v-else v-model="text" :files="files ?? []" :live="live" :busy="busy" :failure="failure" @update:files="(v: File[]) => (files = v)" @submit="$emit('submit')" />
</template>
