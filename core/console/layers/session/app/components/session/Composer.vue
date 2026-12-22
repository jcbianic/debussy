<script setup lang="ts">
defineProps<{ live: boolean; busy: boolean; failure: string }>();
const { t } = useI18n();
const text = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseComposer v-model="text" v-model:files="files" surface="session-message" :busy="busy" :failure="failure" :placeholder="live ? t('session.composer.live') : t('session.composer.idle')" data-test="message" @submit="$emit('submit')" />
</template>
