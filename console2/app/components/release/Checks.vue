<script setup lang="ts">
// Les contrôles que le cœur dit, tels quels : un niveau, un libellé, un détail. Lecture seule.
import type { CheckView } from "../../../contract-guildery/releases";
defineProps<{ checks: CheckView[] }>();
const ic = (l: string) => (l === "ok" ? "ok" : l === "bad" ? "bad" : l === "warn" ? "you" : undefined);
const mark = (l: string) => (l === "ok" ? "✓" : l === "bad" ? "✕" : l === "warn" ? "!" : "·");
</script>

<template>
  <div class="r-list">
    <div v-for="c in checks" :key="c.id" class="r-li"><span class="r-ic" :data-t="ic(c.level)">{{ mark(c.level) }}</span>
      <div><b style="font-weight: 500">{{ c.label }}</b><div v-if="c.detail" class="d">{{ c.detail }}</div></div>
      <span class="r-pill" :data-t="c.level === 'ok' ? 'ok' : c.level === 'bad' ? 'bad' : c.level === 'warn' ? 'warn' : undefined">{{ L.releases.live.shipLevel[c.level] }}</span></div>
  </div>
</template>
