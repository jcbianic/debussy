<script setup lang="ts">
// The form of an idea: a title (the only field required) and a brief, in a dialog. Presenter: it emits the idea; the region sends it and
// closes the dialog. Closing empties what was written.
defineProps<{ busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ submit: [idea: { title: string; brief: string }] }>();
const { t } = useI18n();
const title = ref("");
const brief = ref("");
const ready = computed(() => title.value.trim() !== "");
watch(open, (shown) => { if (!shown) { title.value = ""; brief.value = ""; } });
const send = () => { if (ready.value) emit("submit", { title: title.value.trim(), brief: brief.value.trim() }); };
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('plan.capture.title')" :submit="t('plan.capture.submit')" :busy="busy" :error="failure" :ready="ready" data-test="plan-capture" @submit="send">
    <UFormField :label="t('plan.capture.titleLabel')" required>
      <UInput v-model="title" class="field-wide" autofocus :placeholder="t('plan.capture.titlePlaceholder')" data-test="plan-capture-title" />
    </UFormField>
    <UFormField :label="t('plan.capture.briefLabel')">
      <BaseComposer v-model="brief" surface="plan-brief" mode="form" optional :placeholder="t('plan.capture.briefPlaceholder')" data-test="plan-capture-brief" @submit="send" />
    </UFormField>
  </BaseFormDialog>
</template>
