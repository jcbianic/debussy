<script setup lang="ts">
const MIN = PASSWORD_MIN;
defineProps<{ sending: boolean; failure: string; uninvited?: boolean; name?: string | null }>();   // `uninvited`: the link carries no secret, so there is no password to choose
const emit = defineEmits<{ give: [password: string] }>();
const id = useId();
const password = ref("");
const again = ref("");
const passwordField = useTemplateRef<HTMLInputElement>("passwordField");
const againField = useTemplateRef<HTMLInputElement>("againField");
const problem = ref<"short" | "mismatch" | "">("");
function give() {
  if (password.value.length < MIN) { problem.value = "short"; return passwordField.value?.focus(); }
  if (password.value !== again.value) { problem.value = "mismatch"; return againField.value?.focus(); }
  problem.value = "";
  emit("give", password.value);
}
onMounted(() => passwordField.value?.focus());
</script>

<template>
  <section v-if="uninvited" class="door" data-test="welcome-uninvited">
    <AppCurtainName :name="name" />
    <h1 class="door__title">{{ $t('shell.welcome.title') }}</h1>
    <p class="door__note">{{ $t('shell.welcome.missing') }}<small>{{ $t('shell.welcome.askOne') }}</small></p>
    <UButton class="door__give" to="/login" :label="$t('shell.welcome.haveAccount')" data-test="welcome-login" />
  </section>
  <form v-else class="door" data-test="director-welcome" @submit.prevent="give">
    <AppCurtainName :name="name" />
    <h1 class="door__title">{{ $t('shell.welcome.title') }}</h1>
    <p class="door__hint">{{ $t('shell.welcome.hint', { min: MIN }) }}</p>
    <p v-if="failure" :id="`${id}-error`" class="door__error" role="alert"><i class="door__mark" aria-hidden="true" /><span>{{ failure }}</span></p>
    <p v-else-if="problem" :id="`${id}-error`" class="door__error" role="alert" data-test="welcome-problem"><i class="door__mark" aria-hidden="true" /><span>{{ problem === "short" ? $t('shell.welcome.short', { min: MIN }) : $t('shell.welcome.mismatch') }}</span></p>
    <div class="door__field">
      <label class="door__label" :for="`${id}-password`">{{ $t('shell.welcome.password') }}</label>
      <input :id="`${id}-password`" ref="passwordField" v-model="password" class="door__input" name="password" type="password" autocomplete="new-password" data-test="welcome-password">
    </div>
    <div class="door__field">
      <label class="door__label" :for="`${id}-again`">{{ $t('shell.welcome.confirm') }}</label>
      <input :id="`${id}-again`" ref="againField" v-model="again" class="door__input" name="again" type="password" autocomplete="new-password" data-test="welcome-again">
    </div>
    <UButton class="door__give" type="submit" :label="sending ? $t('shell.welcome.opening') : $t('shell.welcome.open')" :loading="sending" data-test="welcome-give" />
  </form>
</template>
