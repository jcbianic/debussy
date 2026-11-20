<script setup lang="ts">
// The account's quota on the Compte page: a gauge per window (its share, when it starts again), who read it and when, and a way to
// have the probe read it now (a tiny run of Claude Code: it spends a little of the quota). Presenter: the page measures.
import type { AccountQuota } from "../../utils/account";

defineProps<{ quota: AccountQuota | null; busy: boolean; failure: string }>();
defineEmits<{ measure: [] }>();
const { zone } = useFormat();
</script>

<template>
  <section class="account-quota" data-test="account-quota">
    <h2>Quota</h2>
    <ul v-if="quota?.reading?.windows.length" class="account-quota__windows">
      <li v-for="w in quota.reading.windows" :key="w.kind" class="account-quota__window" :data-test="`quota-${w.kind}`">
        <BaseGauge :value="w.reset ? 0 : w.used" :tone="accountTone(w.level)" :mark="w.reset ? null : w.target" :label="quotaPct(w)" :caption="quotaLabel(w)" />
        <p class="account-quota__resets">{{ quotaResets(w, Date.now(), zone) }}</p>
        <p v-if="quotaPace(w)" class="account-quota__pace" :data-pace="w.pace" :data-test="`quota-pace-${w.kind}`">{{ quotaPace(w) }}</p>
      </li>
    </ul>
    <p class="account-hint" data-test="quota-seen">{{ quota ? quotaSeen(quota) : "Le quota ne se lit pas : la passerelle ne répond pas." }}</p>
    <BaseNotice v-if="quota?.problem" tone="bad" icon="i-lucide-circle-alert">La sonde a échoué : {{ quota.problem }}</BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div>
      <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-refresh-cw" label="Mesurer maintenant" :loading="busy"
               title="Un tout petit appel de Claude Code (haiku) : il dépense un peu du quota" data-test="quota-measure" @click="$emit('measure')" />
    </div>
  </section>
</template>
