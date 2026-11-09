<script setup lang="ts">
// Log Claude Code in, in two steps: choose how and start (the gateway starts `claude auth login`), then open the address it gives,
// sign in there, and paste the code that page shows. When the browser of this machine finishes the sign-in on its own, there is no
// code: « Valider » alone ends it. Presenter: the page starts the login and hands the code over.
import type { AccountLogin, AccountMethod } from "../../utils/account";

const props = defineProps<{ login: AccountLogin | null; loggedIn: boolean; starting: boolean; sending: boolean; failure: string }>();
const emit = defineEmits<{ start: [method: AccountMethod]; send: [code: string] }>();
const method = ref<AccountMethod>(props.login?.method ?? "claudeai");
const code = ref("");
function send() { emit("send", code.value.trim()); code.value = ""; }
</script>

<template>
  <section class="account-login" data-test="account-login">
    <h2>{{ loggedIn ? "Changer de compte" : "Connecter Claude Code" }}</h2>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <template v-if="!login">
      <p class="account-hint">Les sessions tournent sous le compte de Claude Code sur cette machine : Debussy demande à Claude Code de s'y connecter, et ne garde rien.</p>
      <BaseSegmented v-model="method" :options="ACCOUNT_METHODS" label="Comment se connecter" />
      <div>
        <UButton icon="i-lucide-log-in" label="Se connecter" :loading="starting" data-test="account-login-start" @click="emit('start', method)" />
      </div>
    </template>
    <template v-else>
      <ol class="account-steps">
        <li>
          Ouvrez la page de connexion et connectez-vous :
          <a :href="login.url" target="_blank" rel="noopener" class="account-link" data-test="account-login-url">ouvrir la page de connexion</a>
        </li>
        <li>Collez ici le code qu'elle affiche (si le navigateur de cette machine a fini la connexion de lui-même, validez sans code).</li>
      </ol>
      <form class="account-code" @submit.prevent="send">
        <UInput v-model="code" placeholder="Code de connexion" aria-label="Code de connexion" autocomplete="off" data-test="account-login-code" />
        <UButton type="submit" icon="i-lucide-check" label="Valider" :loading="sending" data-test="account-login-send" />
        <UButton color="neutral" variant="ghost" label="Recommencer" :disabled="sending" data-test="account-login-again" @click="emit('start', login.method)" />
      </form>
    </template>
  </section>
</template>
