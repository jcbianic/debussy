<script setup lang="ts">
// A provider's section of the Compte page (ADR 0104 D3, card 463 T2a): takes the harness and nothing else, reads and acts through
// useAccountProvider, and draws the same anatomy at every state: the head (logo, name, the pill of its state), a body, a foot. Not connected,
// or being verified: three numbered steps (open the page, paste the code, the automatic check) and the notice of the step that failed under it.
// Connected: who, the quota (or the month's allowance), the account the instance expects, the details folded. What differs between a code and a
// key (words, masked field, who, allowance) is read off the account (`isKeyAccount`), never off the harness's name.
const props = defineProps<{ harness: string }>();
const emit = defineEmits<{ removed: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const p = useAccountProvider(props.harness);
const identity = providerIdentity(props.harness);
const api = ref(false);   // « Utiliser une clé API »: the words of the API key, nothing else changes
const words = computed(() => providerWords(p.account.value, api.value));
const billed = computed(() => isApiKey(p.account.value));   // an API key: no allowance, nothing to read
const isKey = computed(() => isKeyAccount(p.account.value));
const providers = useAccountProviders();   // « Retirer »: the list reloads, and `removed` lets the page drop this section
const { removing, removeFailure } = providers;
async function remove(harness: string) { if (await providers.remove(harness)) emit("removed"); }
const now = useNow();   // since when the quota and the check were read, drawn alike by the server and the browser
const code = ref("");
function send() { void p.send(code.value.trim()); code.value = ""; }
const connected = computed(() => p.phase.value === "in" || p.phase.value === "differs");
const who = computed(() => {
  const a = p.account.value;
  if (!a?.logged_in) return null;
  return isKeyAccount(a) ? keyWho(a, tongue.value) : accountWho(a, tongue.value);
});
const facts = computed(() => {
  const a = p.account.value;
  return a && isKeyAccount(a) ? keyFacts(a, tongue.value) : a ? accountDetails(a, tongue.value) : [];
});
const steps = computed(() => {
  const state = p.steps.value;
  return [
    { title: tongue.value.label(words.value.open), said: state[0] === "current" ? tongue.value.label(words.value.openSaid) : "", state: state[0] },
    { title: tongue.value.label(words.value.paste), said: state[1] === "wait" && p.account.value?.login ? tongue.value.label(words.value.pasteSaid) : "", state: state[1] },
    { title: t("account.step.check"), said: state[2] === "busy" || state[2] === "failed" ? tongue.value.label(words.value.checkSaid) : "", state: state[2] },
  ];
});
const refused = computed(() => tongue.value.label(words.value.refused, { why: p.codeFailure.value }));   // the notice of step 2, in the words of a code or of a key
const asking = computed(() => ["step1", "failCode", "sending"].includes(p.phase.value));
</script>

<template>
  <section v-if="p.account.value || p.unreadable.value" class="provider" data-test="provider-region" :data-provider="harness" :data-fresh="p.fresh.value && p.phase.value === 'in' || undefined" :aria-label="tongue.label(identity.name)">
    <AccountProviderHead :name="tongue.label(identity.name)" :tone="p.pill.value.tone" :text="p.pill.value.text">
      <template #logo><AccountProviderLogo :mark="identity.mark" /></template>
    </AccountProviderHead>
    <div class="provider__body">
      <BaseNotice v-if="p.unreadable.value" tone="bad" icon="i-lucide-unplug">{{ p.unreadable.value }}</BaseNotice>
      <template v-else-if="connected && p.account.value && who">
        <div class="who" data-test="provider-who">
          <p class="who__name">{{ who.name }}</p>
          <p class="who__line">
            <template v-for="part in who.line" :key="part">{{ part }}<span class="sep">·</span></template>
            <span class="ok"><UIcon name="i-lucide-check" class="icon-s" aria-hidden="true" />{{ p.fresh.value ? t("account.justIn") : t("account.verified", { ago: ago(p.quota.value?.probed_at, now, tongue) }) }}</span>
          </p>
        </div>
        <BaseNotice v-if="p.account.value.expected.differs" tone="warn" icon="i-lucide-user-x">{{ accountExpectedSaid(p.account.value.expected, tongue) }}</BaseNotice>
        <AccountAllowance v-if="isKey" :api="billed" :quota="p.quota.value" :now="now" :busy="p.measuring.value" :failure="p.measureFailure.value" @measure="p.measure" />
        <template v-else>
          <AccountQuota :quota="p.quota.value" :now="now" :busy="p.measuring.value" :failure="p.measureFailure.value" @measure="p.measure" />
          <AccountExpected :email="p.account.value.email" :expected="p.account.value.expected" :busy="p.expecting.value" :failure="p.expectFailure.value"
                           @expect="p.expect" />
        </template>
        <BaseDisclosure :label="t('account.details')">
          <BaseFacts :facts="facts" data-test="provider-details" />
          <p v-if="isKey" class="account-hint">{{ t("account.key.notSaid") }}</p>
        </BaseDisclosure>
      </template>
      <template v-else>
        <div class="connect">
          <h3 class="connect__title">{{ tongue.label(words.connect) }}</h3>
          <p v-if="p.phase.value === 'out'" class="account-hint">{{ tongue.label(words.hint) }}</p>
        </div>
        <div v-if="p.found.value" class="found" data-test="provider-found">
          <p class="found__line"><UIcon :name="p.found.value.logged_in ? 'i-lucide-search-check' : 'i-lucide-search-x'" class="icon-s" aria-hidden="true" />{{ providerFound(p.found.value, tongue) }}</p>
          <template v-if="p.found.value.logged_in">
            <p v-if="!isKey" class="account-hint">{{ t("account.found.tab") }}</p>
            <BaseNotice v-if="p.adoptFailure.value" tone="bad" icon="i-lucide-circle-alert">{{ t("account.found.failed", { why: p.adoptFailure.value }) }}</BaseNotice>
            <UButton color="neutral" variant="outline" icon="i-lucide-plug-zap" :label="(isKey ? t('account.useFoundKey') : t('account.useFound'))" :loading="p.adopting.value" data-test="provider-use-found" @click="p.adopt()" />
          </template>
        </div>
        <AccountProviderSteps :steps="steps">
          <template #step-1>
            <BaseNotice v-if="p.phase.value === 'failUrl'" tone="bad" icon="i-lucide-circle-alert">{{ t("account.failed.url", { why: p.urlFailure.value }) }}</BaseNotice>
            <div v-if="p.account.value?.login && p.phase.value === 'step1'" class="step__acts">
              <UButton as="a" :href="p.account.value.login.url" target="_blank" rel="noopener" color="neutral" variant="outline" icon="i-lucide-external-link"
                       :label="tongue.label(words.link)" data-test="account-login-url" />
            </div>
          </template>
          <template #step-2>
            <BaseNotice v-if="p.phase.value === 'failCode'" tone="bad" icon="i-lucide-circle-alert">{{ refused }}</BaseNotice>
            <form v-if="asking" class="account-code" @submit.prevent="send">
              <UInput v-model="code" :type="isKey ? 'password' : 'text'" :placeholder="tongue.label(words.field)" :aria-label="tongue.label(words.field)" autocomplete="off"
                      data-test="account-login-code" />
              <UButton type="submit" icon="i-lucide-check" :label="t('account.validate')" :loading="p.sending.value" data-test="account-login-send" />
              <UButton color="neutral" variant="ghost" :label="t('account.again')" :disabled="p.sending.value" data-test="account-login-again" @click="p.login()" />
            </form>
          </template>
          <template #step-3>
            <template v-if="p.phase.value === 'failCheck'">
              <BaseNotice tone="bad" icon="i-lucide-circle-alert">{{ t("account.failed.check", { why: p.quota.value?.problem || p.measureFailure.value }) }}</BaseNotice>
              <div class="step__acts">
                <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-shield-check" :label="t('account.verify')" :title="t('account.verifyHint')"
                         data-test="provider-recheck" @click="p.verify()" />
              </div>
            </template>
          </template>
        </AccountProviderSteps>
        <div v-if="p.phase.value === 'out' || p.phase.value === 'failUrl'" class="connect__acts">
          <UButton icon="i-lucide-log-in" :label="t('account.logIn')" :loading="p.starting.value" data-test="account-login-start" @click="p.login()" />
          <template v-if="isKey">
            <UButton v-if="api" color="neutral" variant="ghost" :label="t('account.key.usePlan')" data-test="account-use-plan" @click="api = false" />
            <UButton v-else color="neutral" variant="outline" icon="i-lucide-key-round" :label="t('account.key.useApi')" data-test="account-use-api" @click="api = true" />
          </template>
        </div>
        <p v-if="!p.account.value?.logged_in" class="terminal">{{ t("account.terminal") }} <code>{{ tongue.label(words.command) }}</code></p>
      </template>
    </div>
    <AccountProviderFoot :name="tongue.label(identity.name)" :logged-in="!!p.account.value?.logged_in" :removing="removing" :remove-failure="removeFailure" :check-hint="isKey ? t('account.key.verifyHint') : t('account.verifyHint')"
                         :note="isKey ? t('account.key.notRevoked') : ''" :check-in-step="p.phase.value === 'failCheck'" :checking="p.checking.value" :leaving="p.leaving.value" :checked="p.checked.value"
                         :failure="p.logoutFailure.value || p.checkFailure.value" :now="now" @remove="remove(harness)" @check="p.check" @logout="p.logout" />
  </section>
</template>
