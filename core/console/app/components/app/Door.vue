<script setup lang="ts">
import type { Schemas } from "~/utils/gateway.gen";

const props = defineProps<{ sending: boolean; failure: string; login?: string; existed?: boolean; name?: string | null; version?: string | null; phone?: string | null }>();
const { t } = useI18n();
const emit = defineEmits<{ give: [opening: Schemas["Opening"]] }>();
const id = useId();
const INVITE = "debussy director invite <login>";
const login_ = ref(props.login ?? "");
const password = ref("");
const loginField = useTemplateRef<HTMLInputElement>("loginField");
const passwordField = useTemplateRef<HTMLInputElement>("passwordField");
const by = computed(() => (props.version ? t('shell.curtain.poweredBy', { version: props.version.replace(/^v/i, "") }) : null));
const empty = ref<"login" | "password" | "">("");   // what an empty send lacks, said until the next one
const error = computed(() => (empty.value === "login" ? t("shell.door.noLogin") : empty.value ? t("shell.door.noPassword") : props.failure));
const wrong = (field: "login" | "password") => (empty.value ? empty.value === field : !!props.failure);   // a refusal does not say which of the two is wrong
function give() {
  empty.value = !login_.value.trim() ? "login" : !password.value ? "password" : "";   // the button is never disabled: the browser may still fill the fields
  if (empty.value) return (empty.value === "login" ? loginField : passwordField).value?.focus();
  emit("give", { login: login_.value.trim(), password: password.value });
}
onMounted(() => (props.existed ? passwordField : loginField).value?.focus());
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
    <p v-if="existed" class="door__note" role="status" data-test="door-existed">{{ $t('shell.found.exists') }}<i18n-t keypath="shell.found.existsMore" tag="small"><template #command><code>{{ INVITE }}</code></template></i18n-t></p>
    <p v-if="error" :id="`${id}-error`" class="door__error" role="alert"><i class="door__mark" aria-hidden="true" /><span>{{ error }}</span></p>
    <div class="door__field">
      <label class="door__label" :for="`${id}-login`">{{ $t('shell.door.login') }}</label>
      <input :id="`${id}-login`" ref="loginField" v-model="login_" :aria-invalid="wrong('login') || undefined" :aria-describedby="wrong('login') ? `${id}-error` : undefined" class="door__input" name="login" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" data-test="director-login">
    </div>
    <div class="door__field">
      <label class="door__label" :for="`${id}-password`">{{ $t('shell.door.password') }}</label>
      <input :id="`${id}-password`" ref="passwordField" v-model="password" :aria-invalid="wrong('password') || undefined" :aria-describedby="wrong('password') ? `${id}-error` : undefined" class="door__input" name="password" type="password" autocomplete="current-password" data-test="director-password">
    </div>
    <!-- eslint-disable-next-line vue/no-v-html -- byHtml escapes -->
    <span class="curtain__head" v-html="byHtml(name, by)" />
    <UButton class="door__give" type="submit" :label="sending ? $t('shell.door.opening') : $t('shell.door.open')" :loading="sending" data-test="director-give" />
    <AppDoorPhone v-if="phone" :address="phone" />
  </form>
</template>
