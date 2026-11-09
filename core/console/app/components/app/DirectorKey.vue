<script setup lang="ts">
// The form of the console's door: the Director's key, handed over trimmed. Presenter: the login page gives it to the gateway.
defineProps<{ sending: boolean; failure: string }>();
const emit = defineEmits<{ give: [key: string] }>();
const key = ref("");
function give() { if (key.value.trim()) emit("give", key.value.trim()); }
</script>

<template>
  <main class="door" data-test="director-key">
    <form class="door__form" @submit.prevent="give">
      <h1 class="door__title">Debussy</h1>
      <p class="door__hint">
        La console ne s'ouvre qu'au Directeur, qui présente sa clé une fois par navigateur : le lien que <code>debussy start</code> affiche
        la donne, ou collez-la ici.
      </p>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
      <UInput v-model="key" type="password" placeholder="Clé du Directeur" aria-label="Clé du Directeur" autocomplete="off" data-test="director-key-input" />
      <UButton type="submit" icon="i-lucide-key-round" label="Ouvrir la console" :loading="sending" :disabled="!key.trim()" data-test="director-key-give" />
    </form>
  </main>
</template>
