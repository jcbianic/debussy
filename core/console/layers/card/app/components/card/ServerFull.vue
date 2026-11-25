<script setup lang="ts">
// The ceiling of servers reached (ADR 0097): the servers that live in the instance, each with the link to its card, the time it has left and
// a ■ that stops it. It reads nothing and stops nothing: the page does, from the event. Nothing starts by itself afterwards.
import type { CardLiveServer } from "../../utils/cards";
import { cardServerLeft } from "../../utils/cardServer.ts";

const { t } = useI18n();
const props = defineProps<{ servers: CardLiveServer[]; busy?: boolean; now?: number }>();
const emit = defineEmits<{ stop: [card: number, type: string] }>();
const left = (s: CardLiveServer) => cardServerLeft(s.until, props.now ?? Date.now());
</script>

<template>
  <BaseNotice tone="warn" icon="i-lucide-server" data-test="server-full">
    <span>{{ t("card.server.full.count", { n: servers.length }) }}</span>
    <span v-for="s in servers" :key="`${s.card}/${s.type}`" class="srv__other">
      <NuxtLink :to="cardPath({ id: s.card })" data-test="server-full-card">#{{ s.card }} {{ s.title }}</NuxtLink>
      <span v-if="left(s)" class="mono" data-test="server-full-left">{{ t("card.server.left", { n: left(s)!.min }) }}</span>
      <UButton type="button" size="xs" color="neutral" variant="outline" square :disabled="busy" :aria-label="t('card.server.full.stop', { card: s.card })" data-test="server-full-stop" @click="emit('stop', s.card, s.type)"><span class="srv__square" aria-hidden="true" /></UButton>
    </span>
  </BaseNotice>
</template>
