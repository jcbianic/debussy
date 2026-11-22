<script setup lang="ts">
// Writing a skill of the instance from nothing (ADR 0077, D3): its name and what it is for; it is born in skills/<name>/SKILL.md, committed
// with the instance, and filled on its page. Presenter: the page writes it (useLibrary).

const { t } = useI18n();
defineProps<{ busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
const emit = defineEmits<{ write: [name: string, description: string] }>();
const name = ref("");
const description = ref("");
const submit = () => { const s = toNewSkill(name.value, description.value); emit("write", s.name, s.description); };
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('agent.libraryPage.write')" :trigger="t('agent.libraryPage.write')" trigger-icon="i-lucide-pen-line" color="neutral" variant="outline"
                  :submit="t('agent.skillWrite.create')" :busy="busy" :error="error" :ready="!!toNewSkill(name, description).name" data-test="skills-write-open" @submit="submit">
    <p class="agent-title">{{ t("agent.skillWrite.help") }}</p>
    <UInput v-model="name" :placeholder="t('agent.skillWrite.namePlaceholder')" :aria-label="t('agent.skillWrite.name')" data-test="skills-write-name" />
    <UTextarea v-model="description" data-editor :rows="2" :placeholder="t('agent.skillWrite.descriptionPlaceholder')" :aria-label="t('agent.skillWrite.description')" data-test="skills-write-description" />
  </BaseFormDialog>
</template>
