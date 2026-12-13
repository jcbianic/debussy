<script setup lang="ts">
import type { Account, AccountKey } from "../../utils/account";
// The body of the Compte page (ADR 0104 D3, card 463 T3b): a section per provider the instance added, and the way to add the others. A new
// instance has none: the page opens empty, with one button. Each section reads and acts apart (AccountProviderRegion); this one reads the
// ledger's list of added providers, and adds one (PUT) or sees one go (its section's « Retirer »).
const { providers, reload, add, adding, addFailure } = useAccountProviders();   // the page awaited the first read (ADR 0104 D3)
const found = ref<Record<string, Account | AccountKey>>({});   // what this machine has for each provider to add, read when the choice opens
async function look() {
  const api = useAccountApi();
  for (const harness of left.value) api.found(harness).then((f) => { found.value = { ...found.value, [harness]: f }; }, () => undefined);
}
const added = computed(() => (providers.value ?? []).filter((p) => p.added).map((p) => p.harness));
const left = computed(() => (providers.value ?? []).filter((p) => !p.added).map((p) => p.harness));
</script>

<template>
  <div class="providers">
    <AccountProviderRegion v-for="harness in added" :key="harness" :harness="harness" @removed="reload" />
    <AccountProviderAdd :left="left" :empty="!added.length && providers !== null" :busy="adding" :failure="addFailure" :found="found" @pick="add" @open="look" />
  </div>
</template>
