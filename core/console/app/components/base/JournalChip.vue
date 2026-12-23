<script setup lang="ts">
// An owner in the day's glance: by its number where the page is about one board, by its title (`titled`), its number and its board under it, where the page mixes them.
import type { JournalOwnerRef } from "~/utils/journal";

const props = defineProps<{ of: JournalOwnerRef; to?: string; titled?: boolean; tone?: "ok" | "bad" | "wait"; what?: string; since?: string }>();
const { t } = useI18n();
const number = computed(() => (props.of.owner.startsWith("card:") ? t("shell.journal.cardRef", { id: props.of.owner.slice(5) }) : ""));
const bare = computed(() => number.value || props.of.name || props.of.owner.split(":").slice(1).join(":"));
const named = computed(() => !!props.titled && !!number.value && !!props.of.name);
const label = computed(() => (named.value ? props.of.name : bare.value));
const under = computed(() => (!named.value ? "" : props.of.board ? t("shell.journal.glance.onBoard", { ref: number.value, board: props.of.board }) : number.value));
const tip = computed(() => [props.of.name, props.what].filter(Boolean).join(" : "));
</script>

<template>
  <span class="journal-chip" :data-tone="tone" :data-titled="named || undefined">
    <UTooltip :text="tip" :disabled="!tip">
      <NuxtLink v-if="to" :to="to" class="journal-chip__label">{{ label }}</NuxtLink>
      <span v-else class="journal-chip__label">{{ label }}</span>
    </UTooltip>
    <small v-if="since" class="journal-chip__since">{{ named ? `· ${since}` : t("shell.journal.glance.sinceWhen", { duration: since }) }}</small>
    <small v-if="under" class="journal-chip__under">{{ under }}</small>
  </span>
</template>
