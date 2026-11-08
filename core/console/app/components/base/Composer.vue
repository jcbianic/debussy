<script setup lang="ts">
// Écrire et envoyer : une zone de texte, l'erreur du dernier envoi, le bouton. Les attributs du composant vont à la zone de texte.
defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; rows?: number }>(),
  { placeholder: "", busy: false, failure: "", label: "Envoyer", icon: "i-lucide-send", rows: 3 });
const text = defineModel<string>({ required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <form class="form-stack form-stack--start" @submit.prevent="$emit('submit')">
    <UTextarea v-model="text" class="field-wide" :rows="rows" :placeholder="placeholder" v-bind="$attrs" />
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <UButton type="submit" :label="label" :icon="icon" :loading="busy" :disabled="!text.trim()" />
  </form>
</template>
