<script setup lang="ts">
// The form of the console's door, in the cartouche of the curtain (card 178): a Director's login and password (ADR 0107), the login
// handed over trimmed, the password as typed. Presenter: the login page gives it to the gateway.
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ sending: boolean; failure: string; name?: string | null; version?: string | null }>();   // `name`, `version`: the kept instance's, for the mention
const { t } = useI18n();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const id = useId();
const login_ = ref("");
const password = ref("");
const loginField = useTemplateRef<HTMLInputElement>("loginField");
const passwordField = useTemplateRef<HTMLInputElement>("passwordField");
// The mention and, below 520 px, the name's text (curtain.css): the same line as the cartouche's.
const by = computed(() => (props.version ? t('shell.curtain.poweredBy', { version: props.version.replace(/^v/i, "") }) : null));
// The first field still empty, else the one that holds the secret: where the focus goes.
const emptyField = () => (!login_.value.trim() ? loginField.value : passwordField.value);
function give() {
  if (!login_.value.trim() || !password.value) return emptyField()?.focus();   // the button is never disabled: the browser may still fill the fields
  emit("give", { login: login_.value.trim(), password: password.value });
}
onMounted(() => loginField.value?.focus());
watch(() => props.failure, async (failure) => {
  if (!failure) return;
  await nextTick();
  const field = passwordField.value;
  field?.focus();
  field?.select();
});
</script>

<template>
  <form class="door" data-test="director-door" @submit.prevent="give">
    <AppCurtainName :name="name" />
    <h1 class="door__title">{{ $t('shell.door.title') }}</h1>
    <p v-if="failure" :id="`${id}-error`" class="door__error" role="alert"><i class="door__mark" aria-hidden="true" /><span>{{ failure }}</span></p>
    <div class="door__field">
      <label class="door__label" :for="`${id}-login`">{{ $t('shell.door.login') }}</label>
      <input :id="`${id}-login`" ref="loginField" v-model="login_" class="door__input" name="login" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" data-test="director-login">
    </div>
    <div class="door__field">
      <label class="door__label" :for="`${id}-password`">{{ $t('shell.door.password') }}</label>
      <input :id="`${id}-password`" ref="passwordField" v-model="password" :aria-invalid="failure ? true : undefined" :aria-describedby="failure ? `${id}-error` : undefined" class="door__input" name="password" type="password" autocomplete="current-password" data-test="director-password">
    </div>
    <!-- eslint-disable-next-line vue/no-v-html -- byHtml escapes -->
    <span class="curtain__head" v-html="byHtml(name, by)" />
    <UButton class="door__give" type="submit" :label="sending ? $t('shell.door.opening') : $t('shell.door.open')" :loading="sending" data-test="director-give" />
  </form>
</template>
