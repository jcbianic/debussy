<script setup lang="ts">
// The form of the console's door: the Director's login (their name, their password) once they have set it, else their key; handed
// over trimmed, the password as typed. Presenter: the login page gives it to the gateway.
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ asks: Schemas["Director"]["asks"]; sending: boolean; failure: string }>();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const START = "debussy start", PASSWORD = "debussy director password --name …";   // commands: not text to translate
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
      <h1 class="door__title">{{ $t('shell.door.title') }}</h1>
      <p v-if="asks === 'login'" class="door__hint">{{ $t('shell.door.hintLogin') }}</p>
      <i18n-t v-else keypath="shell.door.hintKey" tag="p" class="door__hint">
        <template #start><code>{{ START }}</code></template>
        <template #password><code>{{ PASSWORD }}</code></template>
      </i18n-t>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
      <template v-if="asks === 'login'">
        <UInput v-model="name" data-no-extension :placeholder="$t('shell.door.name')" :aria-label="$t('shell.door.name')" autocomplete="username" data-test="director-name" />
        <UInput v-model="password" type="password" :placeholder="$t('shell.door.password')" :aria-label="$t('shell.door.password')" autocomplete="current-password" data-test="director-password" />
      </template>
      <UInput v-else v-model="key" type="password" :placeholder="$t('shell.door.key')" :aria-label="$t('shell.door.key')" autocomplete="off" data-test="director-key-input" />
      <UButton type="submit" icon="i-lucide-key-round" :label="$t('shell.door.open')" :loading="sending" :disabled="!ready" data-test="director-give" />
    </form>
  </main>
</template>
