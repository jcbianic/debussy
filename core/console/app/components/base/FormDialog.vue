<script setup lang="ts">
// Un formulaire dans une fenêtre : le bouton qui l'ouvre, les champs (slot par défaut), l'erreur, le bouton qui l'envoie.
// Les attributs du composant vont au bouton qui l'ouvre. Il n'envoie rien lui-même : il émet `submit`.
defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ title: string; trigger: string; triggerIcon?: string; submit: string; busy?: boolean; error?: string; ready?: boolean }>(),
  { triggerIcon: "i-lucide-plus", busy: false, error: "", ready: true });
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ submit: [] }>();
</script>

<template>
  <UModal v-model:open="open" :title="title">
    <UButton :icon="triggerIcon" :label="trigger" v-bind="$attrs" />
    <template #body>
      <form class="form-stack" @submit.prevent="$emit('submit')">
        <slot />
        <UAlert v-if="error" color="error" variant="subtle" :title="error" />
        <UButton type="submit" :label="submit" :loading="busy" :disabled="!ready" />
      </form>
    </template>
  </UModal>
</template>
