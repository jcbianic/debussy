<script setup lang="ts">
// The header's pill: a newer version of Debussy is published (or, for a dev instance, commits are to be pulled); it leads to the Instance page. Nothing when it is up to date.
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
