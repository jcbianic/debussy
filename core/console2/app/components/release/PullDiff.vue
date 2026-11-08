<script setup lang="ts">
// Le diff d'une PR (GET …/diff?ctx=), lu à la demande dans le checkout local par la passerelle. Lecture seule, pas de commentaires.
import type { PullDiffView } from "../../../contract-guildery/releases";
const props = defineProps<{ diff: PullDiffView | null; busy: boolean; error: string; ctx: "3" | "fn" | "all" }>();
const emit = defineEmits<{ load: [ctx?: "3" | "fn" | "all"] }>();
const R = L.releases.pull;
const open = ref<Record<string, boolean>>({});
const CTX = ["3", "fn", "all"] as const;
const mark = { "+": "add", "-": "del", " ": "ctx" } as const;
const totals = computed(() => (props.diff?.files ?? []).reduce((a, f) => ({ a: a.a + f.additions, d: a.d + f.deletions }), { a: 0, d: 0 }));
</script>

<template>
  <div class="r-stack" style="gap: 10px">
    <div class="r-row" style="gap: 8px; flex-wrap: wrap">
      <button v-if="!diff && !busy && !error" type="button" class="r-btn" @click="emit('load')">{{ R.diffLoad }}</button>
      <template v-else>
        <div class="r-seg" role="group" :aria-label="R.diff"><button v-for="c in CTX" :key="c" type="button" :aria-pressed="ctx === c" :disabled="busy" @click="emit('load', c)">{{ R.diffCtx[c] }}</button></div>
        <button type="button" class="r-btn" data-sm :disabled="busy" @click="emit('load')">{{ R.diffReload }}</button>
        <span v-if="diff" class="r-diffstat"><span>{{ R.diffFiles(diff.files.length) }}</span><span><b class="r-mono" style="color: var(--sk-ok)">+{{ totals.a }}</b> / <b class="r-mono" style="color: var(--sk-bad)">−{{ totals.d }}</b></span></span>
      </template>
    </div>
    <p v-if="busy" class="r-cap" role="status">{{ R.diffLoading }}</p>
    <p v-else-if="error" class="r-cap" role="alert">{{ R.diffFailed }} : {{ error }}</p>
    <template v-else-if="diff">
      <p v-if="!diff.files.length" class="r-cap">{{ R.diffNone }}</p>
      <details v-for="f in diff.files" :key="f.path" :open="open[f.path] ?? diff.files.length <= 3" @toggle="open[f.path] = ($event.target as HTMLDetailsElement).open">
        <summary class="r-mono" style="cursor: pointer; font-size: 12px">{{ f.path }}<template v-if="f.previous && f.previous !== f.path"> ← {{ f.previous }}</template>
          · <span style="color: var(--sk-ok)">+{{ f.additions }}</span> <span style="color: var(--sk-bad)">−{{ f.deletions }}</span></summary>
        <p v-if="f.binary" class="r-cap">{{ R.diffBinary }}</p>
        <pre v-else class="r-diff" tabindex="0"><template v-for="(h, hi) in f.hunks" :key="hi"><span data-k="hunk">{{ h.header }}</span><span v-for="(l, li) in h.lines" :key="li" :data-k="mark[l.t]">{{ l.t }}{{ l.text }}</span></template></pre>
      </details>
      <p v-if="diff.truncated" class="r-cap">{{ R.diffTruncated(diff.omitted ?? 0) }}</p>
    </template>
  </div>
</template>
