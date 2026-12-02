<script setup lang="ts">
// The Mistral Vibe account, beside Claude Code's on the Compte page: a key made at the Mistral console and kept in the instance's
// folder. Not there: the command that signs in with Vibe's own screen (run in the instance's folder, no button: it needs a terminal), then, as a
// fallback, start a login, open the console, paste the key in a masked field (it is sent once and never drawn back). There:
// its last four characters, where it is read from, « Vérifier » (the smallest run of Vibe) and « Se déconnecter ». Vibe says neither who
// nor which plan: nothing of it is shown. Presenter: the page starts, sends, checks and logs out.
import type { AccountCheck, AccountKey } from "../../utils/account";
import AccountLogout from "./Logout.vue";

const { t } = useI18n();
const tongue = useTongue();
defineProps<{ account: AccountKey; starting: boolean; sending: boolean; failure: string; leaving: boolean; logoutFailure: string;
  checking: boolean; check: AccountCheck | null; checkFailure: string; now: number }>();
const emit = defineEmits<{ start: []; send: [key: string]; logout: []; check: [] }>();
const key = ref("");
function send() { emit("send", key.value.trim()); key.value = ""; }
</script>

<template>
  <section class="account-key" data-test="account-key">
    <h2>{{ t("account.key.title") }}</h2>
    <BaseNotice v-if="failure || logoutFailure || checkFailure" tone="bad" icon="i-lucide-circle-alert">{{ failure || logoutFailure || checkFailure }}</BaseNotice>
    <template v-if="account.logged_in">
      <div class="account-key__state">
        <BasePill :tone="keyVerdict(account, tongue).tone" data-test="account-key-verdict">{{ keyVerdict(account, tongue).text }}</BasePill>
      </div>
      <BaseFacts :facts="keyFacts(account, tongue)" data-test="account-key-facts" />
      <p class="account-hint">{{ t("account.key.notSaid") }}</p>
      <p v-if="check" class="account-hint" data-test="account-key-checked" :data-ok="check.ok">{{ checkSaid(check, now, tongue) }}</p>
      <p class="account-hint" data-test="account-key-revoke">{{ t("account.key.notRevoked") }}</p>
      <div class="account-key__acts">
        <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-shield-check" :label="t('account.key.verify')" :title="t('account.key.verifyHint')"
                 :loading="checking" data-test="account-key-check" @click="emit('check')" />
        <AccountLogout :busy="leaving" @logout="emit('logout')" />
      </div>
      <slot />
    </template>
    <template v-else>
      <p class="account-hint" data-test="account-key-out">{{ keyVerdict(account, tongue).text }}. {{ t("account.key.hint") }}</p>
      <div class="account-key__command" data-test="account-key-command">
        <p class="account-hint">{{ t("account.key.command") }}</p>
        <code class="account-key__line">{{ t("account.key.commandLine") }}</code>
        <p class="account-hint">{{ t("account.key.commandOr") }}</p>
      </div>
      <div v-if="!account.login">
        <UButton icon="i-lucide-log-in" :label="t('account.logIn')" :loading="starting" data-test="account-key-start" @click="emit('start')" />
      </div>
      <template v-else>
        <ol class="account-steps">
          <li>
            {{ t("account.key.openConsole") }}
            <a :href="account.login.url" target="_blank" rel="noopener" class="account-link" data-test="account-key-url">{{ t("account.key.openConsoleLink") }}</a>
          </li>
          <li>{{ t("account.key.pasteKey") }}</li>
        </ol>
        <form class="account-code" @submit.prevent="send">
          <UInput v-model="key" type="password" :placeholder="t('account.key.field')" :aria-label="t('account.key.field')" autocomplete="off"
                  data-test="account-key-field" />
          <UButton type="submit" icon="i-lucide-check" :label="t('account.validate')" :loading="sending" data-test="account-key-send" />
          <UButton color="neutral" variant="ghost" :label="t('account.again')" :disabled="sending" data-test="account-key-again" @click="emit('start')" />
        </form>
      </template>
    </template>
  </section>
</template>
