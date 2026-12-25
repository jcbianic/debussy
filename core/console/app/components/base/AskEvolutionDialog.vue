<script setup lang="ts">
defineProps<{ from: string; fromName: string; target: string; busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ asked: [] }>();
const { t } = useI18n();
</script>

<template>
  <UModal v-model:open="open" :title="t('shell.evolution.title')">
    <template #body>
      <BaseAskEvolution v-model:message="message" v-model:files="files" :from="from" :from-name="fromName" :target="target" :busy="busy" :failure="failure" @asked="$emit('asked')" />
      <slot />
    </template>
  </UModal>
</template>
