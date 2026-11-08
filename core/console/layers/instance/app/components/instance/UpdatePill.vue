<script setup lang="ts">
// La pastille de l'en-tête : une version plus récente de Debussy est publiée (ou, instance de dev, des commits sont à tirer) ; elle mène à la page Instance. Rien quand il est à jour.
import { updateLag, updatePill, type UpdateCheck } from "../../utils/instance";

defineProps<{ update: UpdateCheck | null }>();
</script>

<template>
  <NuxtLink v-if="updatePill(update)" to="/instance" class="instance-pill" data-test="update-pill" :title="update ? `En retard de ${updateLag(update)} : ${update.behind.join(', ')}` : ''">
    <BasePill tone="warn">
      <UIcon name="i-lucide-arrow-up-circle" class="icon-s" />{{ updatePill(update) }}
    </BasePill>
  </NuxtLink>
</template>
