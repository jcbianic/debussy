<script setup lang="ts">
defineProps<{ from: string; fromName: string; target: string; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ asked: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="ask-evolution" data-test="ask-evolution" :data-from="from">
    <BaseAskEvolutionTo :target="target" :from-name="fromName" />
    <BaseComposer v-model="message" v-model:files="files" surface="card-brief" :busy="busy" :failure="failure" :label="t('shell.evolution.send')" icon="i-lucide-sprout"
                  :placeholder="t('shell.evolution.write')" data-test="ask-evolution-composer" @submit="$emit('asked')" />
    <span class="ask-evolution__hint">{{ t('shell.evolution.hint') }}</span>
  </div>
</template>
