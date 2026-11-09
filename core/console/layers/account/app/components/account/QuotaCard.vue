<script setup lang="ts">
// The header's card: the account's quota at a glance (each window's share, tinted by its level), a link to its tab of the Observabilité
// page, where its consumption is drawn. Dimmed when the reading is stale; nothing before a first reading.
import type { AccountQuota } from "../../utils/account";

defineProps<{ quota: AccountQuota | null }>();
</script>

<template>
  <NuxtLink v-if="quota?.reading?.windows.length" to="/observability/quota" class="quota-card" :data-tone="quotaLevel(quota)" :data-stale="!quota.fresh || undefined"
            :title="`Quota du compte : ${quotaSeen(quota)}`" data-test="quota-card">
    <UIcon name="i-lucide-gauge" class="icon-s" />
    <span class="quota-card__dot" aria-hidden="true" />
    <span v-for="w in quota.reading.windows" :key="w.kind" class="quota-card__value num" :data-tone="quotaTone(w)">
      <small>{{ quotaShort(w) }}</small>{{ quotaPct(w) }}
    </span>
  </NuxtLink>
</template>
