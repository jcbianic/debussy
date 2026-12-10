<script setup lang="ts">
// The logins, as the terminal's `debussy director list` gives them (card 449): each login, its name and its state (active, invited,
// revoked), « vous » on the badge's, an initial in place of an image (the gateway serves only one's own). Away from the hub's machine
// it says where logins are managed. It holds no rule: the gateway says `manages`. An invited login's row has « Nouveau lien »
// (which the region answers), at the hub's machine alone.
import type { InstanceLogins } from "../../utils/instance";

defineProps<{ logins: InstanceLogins }>();
defineEmits<{ renew: [login: string] }>();
const { t } = useI18n();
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
      </li>
    </ul>
    <BaseNotice v-if="!logins.manages" icon="i-lucide-monitor" data-test="logins-away">{{ t("instance.logins.away") }}</BaseNotice>
  </section>
</template>
