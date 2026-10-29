<script setup lang="ts">
import { cardLink } from "~/utils/home";

// « Reprendre » : la dernière fiche ouverte sur cet appareil.
const props = defineProps<{ item: { task: string; title: string; context: string; agoMin: number } }>();
const link = computed(() => cardLink(props.item.task));
</script>

<template>
  <HomePanel id="home-resume" title="Reprendre">
    <div class="resume">
      <div class="rt">
        <span class="idc"><b>{{ item.task }}</b><ContextChip :context="item.context" size="sm" /></span>
        <NuxtLink class="tlink" :to="link" :title="item.title">{{ item.title }}</NuxtLink>
        <span class="mut">ouverte {{ ago(item.agoMin) }}</span>
      </div>
      <UButton label="Reprendre" size="sm" color="neutral" variant="outline" :to="link" :aria-label="`Reprendre ${item.task}`" />
    </div>
  </HomePanel>
</template>

<style scoped>
.resume { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; justify-content: space-between; }
.rt { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 1 160px; }
.idc { display: inline-flex; align-items: center; gap: 7px; white-space: nowrap; }
.idc b { font: 600 12px var(--sk-font-mono); letter-spacing: .02em; color: var(--sk-ink); }
.tlink { display: block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; color: inherit; text-decoration: none; }
.tlink:hover { text-decoration: underline; text-underline-offset: 3px; }
.mut { font-size: 12px; color: var(--sk-ink3); }
</style>
