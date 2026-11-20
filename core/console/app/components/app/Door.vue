<script setup lang="ts">
// The form of the console's door: the Director's login (their name, their password) once they have set it, else their key; handed
// over trimmed, the password as typed. Presenter: the login page gives it to the gateway.
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ asks: Schemas["Director"]["asks"]; sending: boolean; failure: string }>();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const key = ref("");
const name = ref("");
const password = ref("");
const ready = computed(() => (props.asks === "login" ? !!name.value.trim() && !!password.value : !!key.value.trim()));
function give() {
  if (ready.value) emit("give", props.asks === "login" ? { name: name.value.trim(), password: password.value } : { key: key.value.trim() });
}
</script>

<template>
  <main class="door" data-test="director-door">
    <form class="door__form" @submit.prevent="give">
      <h1 class="door__title">Debussy</h1>
      <p v-if="asks === 'login'" class="door__hint">La console ne s'ouvre qu'au Directeur, pour une journée.</p>
      <p v-else class="door__hint">
        La console ne s'ouvre qu'au Directeur, qui présente sa clé pour une journée : le lien que <code>debussy start</code> affiche la
        donne, ou collez-la ici. Un identifiant et un mot de passe la remplacent : <code>debussy director password --name …</code>
      </p>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
      <template v-if="asks === 'login'">
        <UInput v-model="name" data-no-extension placeholder="Identifiant" aria-label="Identifiant" autocomplete="username" data-test="director-name" />
        <UInput v-model="password" type="password" placeholder="Mot de passe" aria-label="Mot de passe" autocomplete="current-password" data-test="director-password" />
      </template>
      <UInput v-else v-model="key" type="password" placeholder="Clé du Directeur" aria-label="Clé du Directeur" autocomplete="off" data-test="director-key-input" />
      <UButton type="submit" icon="i-lucide-key-round" label="Ouvrir la console" :loading="sending" :disabled="!ready" data-test="director-give" />
    </form>
  </main>
</template>
