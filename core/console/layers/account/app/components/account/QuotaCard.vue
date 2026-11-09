<script setup lang="ts">
// The header's card: the account's quota at a glance (each window's share, tinted by its level), a link to its tab of the Observabilité
// page, where its consumption is drawn. Dimmed when the reading is stale; nothing before a first reading. When Claude Code was seen
// logged in to another account than the one the instance expects, it says so, reading or not, and leads to the Compte page instead.
import type { AccountQuota } from "../../utils/account";

defineProps<{ quota: AccountQuota | null }>();
</script>

<template>
  <NuxtLink v-if="quota?.reading?.windows.length || quota?.expected.differs" :to="quota.expected.differs ? '/account' : '/observability/quota'"
            class="quota-card" :data-tone="accountTone(quota.level)" :data-stale="!quota.fresh || undefined"
            :title="accountExpectedSaid(quota.expected) || `Quota du compte : ${quotaSeen(quota)}`" data-test="quota-card">
    <UIcon name="i-lucide-gauge" class="icon-s" />
    <span class="quota-card__dot" aria-hidden="true" />
    <span v-for="w in quota.reading?.windows" :key="w.kind" class="quota-card__value num" :data-tone="accountTone(w.level)">
      <small>{{ quotaShort(w) }}</small>{{ quotaPct(w) }}
    </span>
    <span v-if="quota.expected.differs" class="quota-card__other" data-test="quota-card-other">
      <UIcon name="i-lucide-user-x" class="icon-s" /><span class="quota-card__other-text">autre compte</span>
    </span>
  </NuxtLink>
</template>
