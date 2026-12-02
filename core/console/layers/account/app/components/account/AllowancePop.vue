<script setup lang="ts">
// Mistral Vibe's group in the header's popover: the month's bar with its share, when it starts again (and « au-delà : facturé à l'usage »
// when going past it is paid by use), or why there is none (an API key pays by use; a key that may not see its usage, which leads to the
// Compte page); who read it and when. A month reached is said, not held. No button, no pace. Presenter: the card gives it the reading.
import type { AccountQuota } from "../../utils/account";

const props = defineProps<{ quota: AccountQuota; now: number }>();
const emit = defineEmits<{ leave: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const shown = computed(() => allowanceOf(props.quota));
const closed = computed(() => (shown.value === "windows" ? quotaClosed(props.quota, props.now, zone.value, tongue.value) : ""));
</script>

<template>
  <section class="quota-pop__harness" data-test="allowance-pop">
    <p class="quota-pop__name" data-test="allowance-pop-name">{{ t("account.allowance.name") }}</p>
    <ul v-if="shown === 'windows'" class="quota-pop__list">
      <li v-for="w in quota.reading!.windows" :key="w.kind" class="quota-pop__row" :data-test="`allowance-pop-${w.kind}`">
        <span class="quota-pop__label">{{ quotaLabel(w, tongue) }}</span>
        <svg class="quota-pop__bar" :data-tone="accountTone(w.level)" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
          <rect class="quota-pop__track" width="100" height="6" rx="3" />
          <rect class="quota-pop__fill" :width="w.reset ? 0 : Math.min(100, Math.max(2, w.used * 100))" height="6" rx="3" />
        </svg>
        <span class="quota-pop__pct num">{{ quotaPct(w) }}</span>
        <span class="quota-pop__detail">{{ quotaResets(w, now, zone, tongue) }}<template v-if="quotaBeyond(w, tongue)"> · {{ quotaBeyond(w, tongue) }}</template></span>
      </li>
    </ul>
    <div v-if="closed" class="quota-hold" data-test="allowance-pop-closed">
      <p class="quota-hold__said"><UIcon name="i-lucide-clock" class="icon-s" /><span><b>{{ closed }}</b></span></p>
    </div>
    <p v-if="shown === 'billed'" class="quota-pop__none" data-test="allowance-pop-billed"><UIcon name="i-lucide-receipt-text" class="icon-s" /><span>{{ t("account.allowance.billed") }}</span></p>
    <template v-if="shown === 'denied'">
      <p class="quota-pop__none" data-test="allowance-pop-denied"><UIcon name="i-lucide-eye-off" class="icon-s" /><span>{{ t("account.allowance.denied") }}</span></p>
      <NuxtLink to="/account" class="quota-pop__link" data-test="allowance-pop-account" @click="emit('leave')">
        {{ t("account.seeAccount") }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
      </NuxtLink>
    </template>
    <p v-else class="quota-pop__seen" data-test="allowance-pop-seen">{{ quotaSeen(quota, now, tongue) }}</p>
    <BaseNotice v-if="quota.problem" tone="bad" icon="i-lucide-circle-alert">{{ t("account.allowance.failed", { problem: quota.problem }) }}</BaseNotice>
  </section>
</template>
