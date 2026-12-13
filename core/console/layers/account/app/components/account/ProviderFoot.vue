<script setup lang="ts">
// The foot of a provider's section, the same for each: « Vérifier » and « Se déconnecter » once connected (« Vérifier » moves under step 3
// when the check failed), and what the check found. Presenter: the section checks and logs out.
import type { AccountCheck } from "../../utils/account";
import AccountLogout from "./Logout.vue";

defineProps<{ name: string; loggedIn: boolean; removing: boolean; removeFailure: string; checkHint: string; note?: string; checkInStep: boolean; checking: boolean; leaving: boolean; checked: AccountCheck | null; failure: string; now: number }>();
const emit = defineEmits<{ check: []; logout: []; remove: [] }>();
const confirming = ref(false);
function remove() { confirming.value = false; emit("remove"); }
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <footer class="provider__foot" data-test="provider-foot">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <template v-if="confirming">
      <div class="confirm" data-test="provider-remove-ask">
        <BaseNotice tone="warn" icon="i-lucide-trash-2">{{ t("account.removeConfirm", { name }) }}</BaseNotice>
        <div class="step__acts">
          <UButton size="sm" icon="i-lucide-trash-2" :label="t('account.removeYes')" :loading="removing" data-test="provider-remove-yes" @click="remove" />
          <UButton size="sm" color="neutral" variant="ghost" :label="t('account.cancel')" data-test="provider-remove-no" @click="confirming = false" />
        </div>
      </div>
    </template>
    <template v-else>
    <template v-if="loggedIn">
    <UButton v-if="!checkInStep" color="neutral" variant="outline" size="sm" icon="i-lucide-shield-check" :label="t('account.verify')"
             :title="checkHint" :loading="checking" data-test="provider-check" @click="emit('check')" />
    <AccountLogout :busy="leaving" @logout="emit('logout')" />
    </template>
    <span class="provider__gap" />
    <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-trash-2" :label="t('account.remove')" data-test="provider-remove" @click="confirming = true" />
    </template>
    <BaseNotice v-if="removeFailure" tone="bad" icon="i-lucide-circle-alert" class="foot__fail">{{ removeFailure }}</BaseNotice>
    <p v-if="note" class="account-hint" data-test="provider-note">{{ note }}</p>
    <p v-if="checked" class="account-hint" :data-ok="checked.ok" data-test="provider-checked">{{ providerChecked(checked, now, tongue) }}</p>
  </footer>
</template>
