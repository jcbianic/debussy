<script setup lang="ts">
// The form of the first login, in the cartouche of the curtain (ADR 0107, card 413): the hub's key (asked only when the link did not carry
// it), a login, a display name, and a password typed twice. Checked here before it is handed over (the gateway says the same rules in
// 422); the login and the name trimmed, the password as typed. Presenter: /login gives it to the gateway.
import type { FoundingFault } from "~/utils/director";

type Field = FoundingFault["field"];
const props = defineProps<{ asksKey: boolean; sending: boolean; failure: string; failField?: Field | ""; name?: string | null; version?: string | null }>();   // `failField`: the field a refusal of the gateway points at
const emit = defineEmits<{ found: [founding: { key: string; login: string; name: string; password: string }] }>();
const { t } = useI18n();
const tongue = useTongue();
const id = useId();
const min = PASSWORD_MIN;
const START = "debussy start";   // commands and files, said as they are in both languages
const KEY_FILE = "director.key";
const values = reactive<Record<Field, string>>({ key: "", login: "", name: "", password: "", again: "" });
const problem = ref<FoundingFault | null>(null);
const fields = reactive<Partial<Record<Field, HTMLInputElement | null>>>({});
const by = computed(() => (props.version ? t('shell.curtain.poweredBy', { version: props.version.replace(/^v/i, "") }) : null));
const alert = computed(() => (problem.value && problem.value.problem !== "empty" ? foundingText(problem.value.problem, tongue.value) : props.failure));
const invalid = computed<Field | "">(() => (problem.value && problem.value.problem !== "empty" ? problem.value.field : props.failure ? props.failField ?? "" : ""));
const focusOn = (field: Field | "") => { const el = field ? fields[field] : null; el?.focus(); return el; };

function give() {
  if (props.sending) return;
  problem.value = foundingFault({ key: props.asksKey ? values.key : null, login: values.login, name: values.name, password: values.password, again: values.again });
  if (problem.value) return focusOn(problem.value.field);
  emit("found", { key: props.asksKey ? values.key.trim() : "", login: values.login.trim(), name: values.name.trim(), password: values.password });
}
onMounted(() => focusOn(props.asksKey ? "key" : "login"));
// A refusal points at its field; a key asked afresh (after a wrong one) is empty and takes the focus, the other fields keep what was typed.
watch(() => props.asksKey, async (asks) => {
  if (asks) values.key = "";
  await nextTick();
  focusOn(asks ? "key" : "login");   // a link's key is read after the page is drawn: the field it makes needless goes
});
watch(() => props.failure, async (failure) => {
  if (!failure) return;
  await nextTick();
  focusOn(props.failField ?? "")?.select();
});
const describe = (field: Field, ...extra: string[]) => [...extra, invalid.value === field ? `${id}-error` : ""].filter(Boolean).join(" ") || undefined;
const mark = (field: Field) => (invalid.value === field ? true : undefined);
</script>

<template>
  <form class="door" data-test="director-found" novalidate @submit.prevent="give">
    <AppCurtainName :name="name" />
    <h1 class="door__title">{{ $t('shell.found.title') }}</h1>
    <p class="door__hint">{{ $t('shell.found.hint') }}</p>
    <p v-if="alert" :id="`${id}-error`" class="door__error" role="alert" data-test="found-error"><i class="door__mark" aria-hidden="true" /><span>{{ alert }}</span></p>
    <div v-if="asksKey" class="door__field">
      <div class="door__top"><label class="door__label" :for="`${id}-key`">{{ $t('shell.found.key') }}</label></div>
      <input :id="`${id}-key`" :ref="(el) => (fields.key = el as HTMLInputElement | null)" v-model="values.key" :aria-invalid="mark('key')" :aria-describedby="describe('key', `${id}-key-under`)" class="door__input" name="key" type="password" autocomplete="off" data-test="found-key">
      <i18n-t :id="`${id}-key-under`" keypath="shell.found.keyHint" tag="p" class="door__under">
        <template #start><code>{{ START }}</code></template>
        <template #file><code>{{ KEY_FILE }}</code></template>
      </i18n-t>
    </div>
    <div class="door__field">
      <div class="door__top"><label class="door__label" :for="`${id}-login`">{{ $t('shell.found.login') }}</label><span :id="`${id}-login-rule`" class="door__rule">{{ $t('shell.found.loginRule') }}</span></div>
      <input :id="`${id}-login`" :ref="(el) => (fields.login = el as HTMLInputElement | null)" v-model="values.login" :aria-invalid="mark('login')" :aria-describedby="describe('login', `${id}-login-rule`)" class="door__input" name="login" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" data-test="found-login">
    </div>
    <div class="door__field">
      <div class="door__top"><label class="door__label" :for="`${id}-name`">{{ $t('shell.found.name') }}</label><span :id="`${id}-name-rule`" class="door__rule">{{ $t('shell.found.nameRule') }}</span></div>
      <input :id="`${id}-name`" :ref="(el) => (fields.name = el as HTMLInputElement | null)" v-model="values.name" :aria-invalid="mark('name')" :aria-describedby="describe('name', `${id}-name-rule`)" class="door__input" name="name" type="text" autocomplete="name" data-test="found-name">
    </div>
    <div class="door__field">
      <div class="door__top"><label class="door__label" :for="`${id}-password`">{{ $t('shell.found.password') }}</label><span :id="`${id}-password-rule`" class="door__rule">{{ $t('shell.found.passwordRule', { min }) }}</span></div>
      <input :id="`${id}-password`" :ref="(el) => (fields.password = el as HTMLInputElement | null)" v-model="values.password" :aria-invalid="mark('password')" :aria-describedby="describe('password', `${id}-password-rule`)" class="door__input" name="password" type="password" autocomplete="new-password" data-test="found-password">
    </div>
    <div class="door__field">
      <div class="door__top"><label class="door__label" :for="`${id}-again`">{{ $t('shell.found.confirm') }}</label></div>
      <input :id="`${id}-again`" :ref="(el) => (fields.again = el as HTMLInputElement | null)" v-model="values.again" :aria-invalid="mark('again')" :aria-describedby="describe('again')" class="door__input" name="again" type="password" autocomplete="new-password" data-test="found-again">
    </div>
    <!-- eslint-disable-next-line vue/no-v-html -- byHtml escapes -->
    <span class="curtain__head" v-html="byHtml(name, by)" />
    <UButton class="door__give" type="submit" :label="sending ? $t('shell.found.opening') : $t('shell.found.open')" :loading="sending" data-test="found-give" />
  </form>
</template>
