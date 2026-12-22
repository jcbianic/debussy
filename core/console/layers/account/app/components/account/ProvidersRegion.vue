<script setup lang="ts">
import type { Account, AccountKey } from "../../utils/account";
const { providers, reload, add, adding, addFailure } = useAccountProviders();
const found = ref<Record<string, Account | AccountKey>>({});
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
