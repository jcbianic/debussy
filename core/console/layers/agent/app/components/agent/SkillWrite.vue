<script setup lang="ts">
// Writing a skill of the instance from nothing (ADR 0077, D3): its name and what it is for; it is born in skills/<name>/SKILL.md, committed
// with the instance, and filled on its page. Presenter: the page writes it (useSkills).

defineProps<{ busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
const emit = defineEmits<{ write: [name: string, description: string] }>();
const name = ref("");
const description = ref("");
const submit = () => { const s = toNewSkill(name.value, description.value); emit("write", s.name, s.description); };
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Écrire un skill" trigger="Écrire un skill" trigger-icon="i-lucide-pen-line" color="neutral" variant="outline"
                  submit="Créer" :busy="busy" :error="error" :ready="!!toNewSkill(name, description).name" data-test="skills-write-open" @submit="submit">
    <p class="agent-title">Il naît dans skills/&lt;nom&gt;/SKILL.md du dépôt de l'instance, que les agents ne lisent pas : seule une installation le leur donne.</p>
    <UInput v-model="name" placeholder="nom : minuscules, chiffres, - . _" aria-label="Son nom" data-test="skills-write-name" />
    <UTextarea v-model="description" data-editor :rows="2" placeholder="Quand s'en servir, en une phrase" aria-label="Ce qu'il fait" data-test="skills-write-description" />
  </BaseFormDialog>
</template>
