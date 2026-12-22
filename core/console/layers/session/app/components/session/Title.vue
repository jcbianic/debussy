<script setup lang="ts">
const props = defineProps<{ title: string; busy: boolean; failure: string; max?: number; compact?: boolean }>();
const emit = defineEmits<{ save: [title: string] }>();

const { t } = useI18n();
const editing = ref(false);
const draft = ref("");
const edit = () => { draft.value = props.title; editing.value = true; };
const save = () => { emit("save", draft.value.trim()); editing.value = false; };
</script>

<template>
  <div class="sess-title" :data-compact="compact || undefined" data-test="title">
    <form v-if="editing" class="sess-title__form" @submit.prevent="save">
      <UInput v-model="draft" class="sess-title__input" :maxlength="max" :placeholder="t('session.retitle.placeholder')" :aria-label="t('session.retitle.label')" autofocus data-test="title-input" />
      <UButton type="submit" size="sm" :label="t('session.retitle.save')" :loading="busy" data-test="title-save" />
      <UButton type="button" size="sm" color="neutral" variant="ghost" :label="t('session.retitle.cancel')" @click="editing = false" />
    </form>
    <template v-else>
      <button v-if="compact" type="button" class="sess-title__text sess-title__text--edit" :data-empty="!title || undefined" data-test="title-text" @click="edit">{{ title || t('session.retitle.empty') }}</button>
      <span v-else class="sess-title__text" :data-empty="!title || undefined" data-test="title-text">{{ title || t('session.retitle.empty') }}</span>
      <UButton v-if="compact" size="xs" color="neutral" variant="ghost" icon="i-lucide-pencil" :aria-label="t('session.retitle.edit')" data-test="title-edit" @click="edit" />
      <UButton v-else size="xs" color="neutral" variant="ghost" icon="i-lucide-pencil" :label="t('session.retitle.edit')" data-test="title-edit" @click="edit" />
    </template>
    <span v-if="failure" class="sess-title__failure">{{ failure }}</span>
  </div>
</template>
