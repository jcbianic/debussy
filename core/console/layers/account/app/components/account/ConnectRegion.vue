<script setup lang="ts">
// The region of an MCP server's login (ADR 0104 D3, card 352 T5), unfolded under its row on the page of the connectors: it starts the login
// through useAccountConnect, shows the address of the page in clear (copiable), takes the redirect URL it led to and says it is done. Same words, same order as Login.vue. It reads nothing and binds no key; `close` when cancelled.
const props = defineProps<{ server: string }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();
const connect = useAccountConnect(() => props.server);
const code = ref("");
onMounted(() => void connect.start());   // the row already said « Se connecter »: the address comes at once, the first step of Login.vue
async function cancel() { await connect.cancel(); emit("close"); }
function send() { void connect.send(code.value.trim()); code.value = ""; }
</script>

<template>
  <section class="account-connect" data-test="account-connect">
    <BaseNotice v-if="connect.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="account-connect-failure">{{ connect.failure.value }}</BaseNotice>
    <p v-if="connect.done.value" class="account-hint" data-test="account-connect-done"><UIcon name="i-lucide-circle-check" class="icon-s" aria-hidden="true" /> {{ t("account.mcp.done") }}</p>
    <template v-else-if="!connect.login.value">
      <p class="account-hint">{{ t("account.mcp.hint", { server }) }}</p>
      <div class="account-code">
        <UButton icon="i-lucide-log-in" :label="t('account.logIn')" :loading="connect.starting.value" data-test="account-login-start" @click="connect.start()" />
        <UButton color="neutral" variant="ghost" :label="t('account.mcp.cancel')" data-test="account-connect-cancel" @click="cancel" />
      </div>
    </template>
    <template v-else>
      <ol class="account-steps">
        <li>
          {{ t("account.openPage") }}
          <a :href="connect.login.value.url" target="_blank" rel="noopener" class="account-link" data-test="account-login-url">{{ t("account.openPageLink") }}</a>
          <code class="account-connect__url" data-test="account-connect-url">{{ connect.login.value.url }}</code>
        </li>
        <li>{{ t("account.mcp.pasteRedirect") }}</li>
      </ol>
      <form class="account-code" @submit.prevent="send">
        <UInput v-model="code" :placeholder="t('account.mcp.redirect')" :aria-label="t('account.mcp.redirect')" autocomplete="off" data-test="account-login-code" />
        <UButton type="submit" icon="i-lucide-check" :label="t('account.validate')" :loading="connect.sending.value" data-test="account-login-send" />
        <UButton color="neutral" variant="ghost" :label="t('account.again')" :disabled="connect.sending.value" data-test="account-login-again" @click="connect.start()" />
        <UButton color="neutral" variant="ghost" :label="t('account.mcp.cancel')" data-test="account-connect-cancel" @click="cancel" />
      </form>
      <p class="account-hint" data-test="account-connect-waiting">{{ t("account.mcp.waiting") }}</p>
    </template>
  </section>
</template>
