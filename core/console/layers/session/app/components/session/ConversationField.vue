<script setup lang="ts">
// The field of a conversation's region, written once for the thread and for the start: the owner's words (`composer`: its surface, `dataTest`, label, placeholder, whether
// it offers files) in a `BaseComposer`, or, without them, the session's own (`SessionComposer`, whose help says whether a run goes). Presenter: the region keeps the draft and sends.
import type { ComposerSurface } from "~/utils/reword";

defineProps<{
  composer?: { surface: ComposerSurface; dataTest: string; about?: string; label?: string; placeholder?: string; files?: boolean };
  live: boolean; busy: boolean; failure: string;
}>();
const text = defineModel<string>({ required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseComposer v-if="composer" v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="busy" :failure="failure" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" @submit="$emit('submit')" />
  <SessionComposer v-else v-model="text" :files="files ?? []" :live="live" :busy="busy" :failure="failure" @update:files="(v: File[]) => (files = v)" @submit="$emit('submit')" />
</template>
