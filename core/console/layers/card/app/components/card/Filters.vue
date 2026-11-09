<script setup lang="ts">
// Which cards the list shows: those not archived, or the archived ones. The choice is the caller's (it lives in the URL); the gateway
// filters.
import type { CardsShown } from "../../utils/cards";

const shown = defineModel<CardsShown>("shown", { required: true });
const OPTIONS: { id: CardsShown; label: string }[] = [{ id: "current", label: "Actives" }, { id: "archived", label: "Archivées" }];
</script>

<template>
  <BaseToolbar data-test="card-filters"><BaseSegmented v-model="shown" :options="OPTIONS" label="Cartes montrées" /></BaseToolbar>
</template>
