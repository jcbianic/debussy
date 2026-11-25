<script setup lang="ts">
// The form of the console's door, in the cartouche of the curtain (card 178): the Director's login (their name, their password) once they
// have set it, else their key; handed over trimmed, the password as typed. Presenter: the login page gives it to the gateway.
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ asks: Schemas["Director"]["asks"]; sending: boolean; failure: string }>();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const START = "debussy start";   // a command: not text to translate
const id = useId();
const key = ref("");
const name = ref("");
const password = ref("");
const ready = computed(() => (props.asks === "login" ? !!name.value.trim() && !!password.value : !!key.value.trim()));
function give() {
  if (ready.value) emit("give", props.asks === "login" ? { name: name.value.trim(), password: password.value } : { key: key.value.trim() });
}
</script>

<template>
  <form class="door" data-test="director-door" @submit.prevent="give">
    <svg class="curtain__word" viewBox="0 0 34 8" aria-hidden="true"><use href="#curtain-word" /></svg>
    <h1 class="door__title">{{ $t('shell.door.title') }}</h1>
    <i18n-t v-if="asks !== 'login'" keypath="shell.door.hintKey" tag="p" class="door__hint">
      <template #start><code>{{ START }}</code></template>
    </i18n-t>
    <p v-if="failure" :id="`${id}-error`" class="door__error" role="alert"><i class="door__mark" aria-hidden="true" /><span>{{ failure }}</span></p>
    <template v-if="asks === 'login'">
      <div class="door__field">
        <label class="door__label" :for="`${id}-name`">{{ $t('shell.door.name') }}</label>
        <input :id="`${id}-name`" v-model="name" class="door__input" name="name" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" data-test="director-name">
      </div>
      <div class="door__field">
        <label class="door__label" :for="`${id}-password`">{{ $t('shell.door.password') }}</label>
        <input :id="`${id}-password`" v-model="password" class="door__input" name="password" type="password" autocomplete="current-password" data-test="director-password">
      </div>
    </template>
    <div v-else class="door__field">
      <label class="door__label" :for="`${id}-key`">{{ $t('shell.door.key') }}</label>
      <input :id="`${id}-key`" v-model="key" class="door__input" name="key" type="password" autocomplete="off" data-test="director-key-input">
    </div>
    <UButton class="door__give" type="submit" :label="$t('shell.door.open')" :loading="sending" :disabled="!ready" data-test="director-give" />
  </form>
</template>
