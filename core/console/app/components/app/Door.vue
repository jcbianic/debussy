<script setup lang="ts">
// The form of the console's door, in the cartouche of the curtain (card 178): a Director's login (their login, their password) once one
// exists (ADR 0107), else the key; handed over trimmed, the password as typed. Presenter: the login page gives it to the gateway.
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ asks: Schemas["Director"]["asks"]; sending: boolean; failure: string; name?: string | null; version?: string | null }>();   // `name`, `version`: the kept instance's, for the mention
const { t } = useI18n();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const START = "debussy start";   // a command: not text to translate
const id = useId();
const key = ref("");
const login_ = ref("");
const password = ref("");
const loginField = useTemplateRef<HTMLInputElement>("loginField");
const passwordField = useTemplateRef<HTMLInputElement>("passwordField");
const keyField = useTemplateRef<HTMLInputElement>("keyField");
// The mention and, below 520 px, the name's text (curtain.css): the same line as the cartouche's.
const by = computed(() => (props.version ? t('shell.curtain.poweredBy', { version: props.version.replace(/^v/i, "") }) : null));
const login = computed(() => props.asks === "login");
// The first field still empty, else the one that holds the secret: where the focus goes.
function emptyField() {
  if (!login.value) return keyField.value;
  return !login_.value.trim() ? loginField.value : passwordField.value;
}
const secret = () => (login.value ? passwordField.value : keyField.value);
function give() {
  const ready = login.value ? !!login_.value.trim() && !!password.value : !!key.value.trim();
  if (!ready) return emptyField()?.focus();   // the button is never disabled: the browser may still fill the fields
  emit("give", login.value ? { login: login_.value.trim(), password: password.value } : { key: key.value.trim() });
}
onMounted(() => (login.value ? loginField.value : keyField.value)?.focus());
watch(() => props.failure, async (failure) => {
  if (!failure) return;
  await nextTick();
  const field = secret();
  field?.focus();
  field?.select();
});
</script>

<template>
  <form class="door" data-test="director-door" @submit.prevent="give">
    <AppCurtainName :name="name" />
    <h1 class="door__title">{{ $t('shell.door.title') }}</h1>
    <i18n-t v-if="asks !== 'login'" keypath="shell.door.hintKey" tag="p" class="door__hint">
      <template #start><code>{{ START }}</code></template>
    </i18n-t>
    <p v-if="failure" :id="`${id}-error`" class="door__error" role="alert"><i class="door__mark" aria-hidden="true" /><span>{{ failure }}</span></p>
    <template v-if="asks === 'login'">
      <div class="door__field">
        <label class="door__label" :for="`${id}-login`">{{ $t('shell.door.login') }}</label>
        <input :id="`${id}-login`" ref="loginField" v-model="login_" class="door__input" name="login" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" data-test="director-login">
      </div>
      <div class="door__field">
        <label class="door__label" :for="`${id}-password`">{{ $t('shell.door.password') }}</label>
        <input :id="`${id}-password`" ref="passwordField" v-model="password" :aria-invalid="failure ? true : undefined" :aria-describedby="failure ? `${id}-error` : undefined" class="door__input" name="password" type="password" autocomplete="current-password" data-test="director-password">
      </div>
    </template>
    <div v-else class="door__field">
      <label class="door__label" :for="`${id}-key`">{{ $t('shell.door.key') }}</label>
      <input :id="`${id}-key`" ref="keyField" v-model="key" :aria-invalid="failure ? true : undefined" :aria-describedby="failure ? `${id}-error` : undefined" class="door__input" name="key" type="password" autocomplete="off" data-test="director-key-input">
    </div>
    <!-- eslint-disable-next-line vue/no-v-html -- byHtml escapes -->
    <span class="curtain__head" v-html="byHtml(name, by)" />
    <UButton class="door__give" type="submit" :label="sending ? $t('shell.door.opening') : $t('shell.door.open')" :loading="sending" data-test="director-give" />
  </form>
</template>
