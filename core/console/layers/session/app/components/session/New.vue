<script setup lang="ts">
// The form of a new session: a first message, a model and an effort (closed choices). The name, the working folder, the role and the
// thread are optional and folded: most often the Director gives none, and the name is then generated. They are the owner. Presenter:
// the page holds the form (v-model:form) and sends it (useSessionCreation).
import type { Choice } from "../../../../../app/utils/models.ts";
import type { NewSession } from "../../utils/sessions";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewSession>("form", { required: true });
const { t } = useI18n();
const label = useLabel();
const choices = (list: readonly Choice[]) => list.map((c) => ({ id: c.id, label: label(c.label), ...(c.hint ? { hint: label(c.hint) } : {}) }));
const models = computed(() => choices(MODELS));
const efforts = computed(() => choices(EFFORTS));
function set(field: Exclude<keyof NewSession, "files">, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('session.new.title')" :trigger="t('session.new.title')" :submit="t('session.new.start')" :busy="busy" :error="error" :ready="ready" data-test="new-session" @submit="$emit('submit')">
    <UFormField :label="t('session.new.text')" required><BaseComposer surface="session-first" mode="form" :model-value="form.text" :files="form.files" autofocus data-test="new-session-text" @update:model-value="(v) => set('text', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="ready && $emit('submit')" /></UFormField>
    <UFormField :label="t('session.new.model')"><BaseSegmented :model-value="form.model" :options="models" :label="t('session.new.model')" data-test="model" @update:model-value="(v) => set('model', v)" /></UFormField>
    <UFormField :label="t('session.new.effort')" :help="t('session.new.effortHelp')"><BaseSegmented :model-value="form.effort" :options="efforts" :label="t('session.new.effort')" data-test="effort" @update:model-value="(v) => set('effort', v)" /></UFormField>
    <details class="form-more">
      <summary>{{ t('session.new.more') }}</summary>
      <div class="form-stack">
        <UFormField :label="t('session.new.name')" :help="t('session.new.nameHelp')"><UInput :model-value="form.name" class="field-wide" :placeholder="t('session.new.namePlaceholder')" data-test="name" @update:model-value="(v) => set('name', v)" /></UFormField>
        <UFormField :label="t('session.new.cwd')"><UInput :model-value="form.cwd" class="field-wide" :placeholder="t('session.new.cwdPlaceholder')" @update:model-value="(v) => set('cwd', v)" /></UFormField>
        <UFormField :label="t('session.new.role')" :help="t('session.new.roleHelp')"><UInput :model-value="form.role" class="field-wide" :placeholder="t('session.new.rolePlaceholder')" data-test="role" @update:model-value="(v) => set('role', v)" /></UFormField>
        <UFormField :label="t('session.new.thread')" :help="t('session.new.threadHelp')"><UInput :model-value="form.thread" class="field-wide" :placeholder="t('session.new.threadPlaceholder')" @update:model-value="(v) => set('thread', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
