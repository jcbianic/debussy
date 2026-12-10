<script setup lang="ts">
// The logins, as the terminal's `debussy director list` gives them (card 449): each login, its name and its state (active, invited,
// revoked), « vous » on the badge's, an initial in place of an image (the gateway serves only one's own). Away from the hub's machine
// it says where logins are managed. It holds no rule: the gateway says `manages`. An invited login's row has « Nouveau lien »
// (which the region answers), at the hub's machine alone; so has « Révoquer » on a login not revoked, which asks first, says what falls
// (and, on one's own login, the return to the door), and is refused on the only active login with « Inviter un Directeur ». The refusal
// is shown from the list; the gateway holds the rule and says it again if the list was stale (`refused`).
import type { InstanceLogins } from "../../utils/instance";

const props = defineProps<{ logins: InstanceLogins; refused?: string; refusedFor?: string; busy?: boolean }>();
const emit = defineEmits<{ renew: [login: string]; revoke: [login: string]; invite: [] }>();
const { t } = useI18n();
const asking = ref("");
const onlyActive = computed(() => {
  const active = props.logins.logins.filter((l) => l.state === "active");
  return active.length === 1 ? active[0]!.login : "";
});
const states = computed(() => ({ active: t("instance.logins.state.active"), invited: t("instance.logins.state.invited"), revoked: t("instance.logins.state.revoked") }));
</script>

<template>
  <section class="instance-panel instance-logins" :aria-label="t('instance.logins.label')" data-test="logins">
    <header class="instance-panel__head">
      <h2>{{ t("instance.logins.title") }}</h2>
      <span class="num" data-test="logins-count">{{ t("instance.logins.count", { n: logins.logins.length }, logins.logins.length) }}</span>
    </header>
    <ul class="instance-logins__list">
      <li v-for="l in logins.logins" :key="l.login" class="instance-logins__row" :data-state="l.state" :data-test="`logins-row-${l.login}`">
        <span class="instance-logins__initial" aria-hidden="true">{{ l.name.slice(0, 1).toUpperCase() }}</span>
        <span class="instance-logins__who"><b>{{ l.name }}</b> <code>{{ l.login }}</code></span>
        <span v-if="l.login === logins.you" class="instance-logins__you" data-test="logins-you">{{ t("instance.logins.you") }}</span>
        <span class="instance-logins__state">{{ states[l.state] }}</span>
        <UButton v-if="logins.manages && l.state === 'invited'" size="xs" color="neutral" variant="outline" :label="t('instance.logins.renew')" data-test="logins-renew" @click="$emit('renew', l.login)" />
        <UButton v-if="logins.manages && l.state !== 'revoked'" size="xs" color="neutral" variant="outline" :label="t('instance.logins.revoke')" data-test="logins-revoke" @click="asking = l.login" />
        <div v-if="asking === l.login && l.state !== 'revoked'" class="instance-logins__confirm" data-test="logins-confirm">
          <template v-if="l.login === onlyActive">
            <p class="instance-panel__hint" data-tone="bad" role="alert" data-test="logins-last">{{ t("instance.logins.last", { name: l.name }) }}</p>
            <UButton size="xs" color="primary" :label="t('instance.invite.title')" data-test="logins-last-invite" @click="emit('invite')" />
          </template>
          <template v-else>
            <p v-if="l.state === 'invited'">{{ t("instance.logins.confirmInvited", { name: l.name }) }}</p>
            <p v-else>{{ t("instance.logins.confirm", { name: l.name }) }}</p>
            <p v-if="l.login === logins.you" class="instance-panel__hint" data-test="logins-self">{{ t("instance.logins.self") }}</p>
            <p v-if="refused && refusedFor === l.login" class="instance-panel__hint" data-tone="bad" role="alert" data-test="logins-revoke-refused">{{ refused }}</p>
            <UButton size="xs" color="error" :loading="busy" :label="t('instance.logins.revoke')" data-test="logins-confirm-yes" @click="emit('revoke', l.login)" />
          </template>
          <UButton size="xs" color="neutral" variant="ghost" :label="t('instance.logins.cancel')" data-test="logins-confirm-no" @click="asking = ''" />
        </div>
      </li>
    </ul>
    <BaseNotice v-if="!logins.manages" icon="i-lucide-monitor" data-test="logins-away">{{ t("instance.logins.away") }}</BaseNotice>
  </section>
</template>
