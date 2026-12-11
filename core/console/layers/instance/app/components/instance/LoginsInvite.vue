<script setup lang="ts">
// « Inviter un Directeur » (card 449): a login and a display name, then the link to hand over (the console composes it; the form holds
// no rule). A login typed that is invited already points to its row, where « Nouveau lien » is; the gateway's refusals (`ACTIVE`,
// `REVOKED`, `LOGIN`, `NAME`) are shown under the form in its own words.
import type { LoginLine } from "../../utils/instanceLogins";

const props = defineProps<{ logins: LoginLine[]; link: string; issued?: string; refused: string; busy: boolean; loopback: boolean }>();
const emit = defineEmits<{ invite: [login: string, name: string] }>();
const { t } = useI18n();
const login = ref("");
const name = ref("");
const already = computed(() => invitedAlready(login.value, props.logins));
const copied = ref(false);
async function copy() {
  try { await navigator.clipboard.writeText(props.link); copied.value = true; setTimeout(() => { copied.value = false; }, 1500); } catch { copied.value = false; }
}
</script>

<template>
  <section class="instance-panel instance-invite" :aria-label="t('instance.invite.label')" data-test="invite">
    <header class="instance-panel__head"><h2>{{ t("instance.invite.title") }}</h2></header>
    <form class="instance-invite__form" @submit.prevent="emit('invite', login.trim(), name.trim())">
      <label>{{ t("instance.invite.login") }} <input v-model="login" class="instance-invite__field" autocomplete="off" spellcheck="false" data-test="invite-login" ></label>
      <label>{{ t("instance.invite.name") }} <input v-model="name" class="instance-invite__field" autocomplete="off" data-test="invite-name" ></label>
      <UButton type="submit" size="sm" color="primary" :loading="busy" :disabled="!login.trim()" :label="t('instance.invite.submit')" data-test="invite-submit" />
    </form>
    <p v-if="already" class="instance-panel__hint" data-test="invite-already">
      {{ t("instance.invite.already", { login: already.login }) }}
      <UButton size="xs" color="neutral" variant="outline" :label="t('instance.logins.renew')" data-test="invite-already-renew" @click="emit('invite', already.login, '')" />
    </p>
    <p v-if="refused" class="instance-panel__hint" data-tone="bad" role="alert" data-test="invite-refused">{{ refused }}</p>
    <div v-if="link" class="instance-invite__link" data-test="invite-issued">
      <p>{{ t("instance.invite.issued", { login: issued }) }}</p>
      <div class="instance-invite__copy">
        <input :value="link" readonly class="instance-invite__field mono" data-test="invite-link" @focus="($event.target as HTMLInputElement).select()" >
        <UButton size="sm" color="neutral" variant="outline" :icon="copied ? 'i-lucide-check' : 'i-lucide-copy'" :label="t('instance.invite.copy')" data-test="invite-copy" @click="copy" />
      </div>
      <p class="instance-panel__hint" data-test="invite-rules">{{ t("instance.invite.rules") }}</p>
      <BaseNotice v-if="loopback" icon="i-lucide-monitor" data-test="invite-loopback">{{ t("instance.invite.loopback") }}</BaseNotice>
    </div>
  </section>
</template>
