<script setup lang="ts">
// The gesture « Demander une évolution » (ADR 0101): the composer for a request, and its provenance above it: the message becomes a card of the
// instance's own board (`target`), asked from a place (`from`, a key; `fromName`, what a person reads). Tinted with the ok token so that it is not
// taken for a conversation. Presenter: the layer that mounts it owns the draft, sends it through useEvolution and reads the answer.
defineProps<{ from: string; fromName: string; target: string; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ asked: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="ask-evolution" data-test="ask-evolution" :data-from="from">
    <p class="ask-evolution__to" data-test="ask-evolution-to">
      <UIcon name="i-lucide-sprout" class="icon-s" /><b>{{ t('shell.evolution.card') }}</b><UIcon name="i-lucide-arrow-right" class="icon-s" /><span>{{ target }}</span>
      <span class="ask-evolution__from"><UIcon name="i-lucide-corner-down-right" class="icon-s" />{{ fromName }}</span>
    </p>
    <BaseComposer v-model="message" v-model:files="files" surface="card-brief" :busy="busy" :failure="failure" :label="t('shell.evolution.send')" icon="i-lucide-sprout"
                  :placeholder="t('shell.evolution.write')" data-test="ask-evolution-composer" @submit="$emit('asked')" />
    <span class="ask-evolution__hint">{{ t('shell.evolution.hint') }}</span>
  </div>
</template>
