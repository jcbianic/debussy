<script setup lang="ts">
import { cardLink, type WaitItem } from "~/utils/home";

// Une ligne de la file : un cadrage à trancher, une carte bloquée avec sa cause (relançable quand le cœur offre `retry`), ou une carte
// orchestrée qui attend le Director (SUP-5) : sa phrase, et un lien vers l'onglet où il répond. Le lien ne fait que mener : rien n'est répondu ici.
const props = defineProps<{ item: WaitItem; canRetry: boolean; isNew?: boolean }>();
const blocked = computed(() => props.item.blocked);
const waiting = computed(() => props.item.waiting);
const link = computed(() => cardLink(props.item.task, blocked.value ? (blocked.value.kind === "framing" ? "cadrage" : "livraison") : waiting.value ? (waiting.value.gesture === "answer" ? "echanges" : undefined) : "cadrage"));
const action = computed(() => (blocked.value ? "Ouvrir" : waiting.value ? (waiting.value.gesture === "answer" ? "Répondre" : "Ouvrir") : "Trancher"));
// Une carte qui attend une place n'a rien raté (waiting) ; un cadrage en échec dit sa raison telle quelle ; une livraison arrêtée porte un code du cœur, dit en clair.
const head = computed(() => (blocked.value ? blockedHead(blocked.value) : undefined));
const cause = computed(() => (blocked.value && head.value ? (blocked.value.kind === "delivery" && !blocked.value.pool ? stopCause(blocked.value.reason) : head.value.cause) : ""));
const long = computed(() => props.item.waitedMin >= 60);
</script>

<template>
  <li class="row" :class="{ blk: blocked, wt: head?.waiting, dir: waiting }" :data-overdue="waiting?.overdue || undefined">
    <span class="note" aria-hidden="true" />
    <span class="idc"><b :title="item.task">{{ item.task }}</b><ContextChip :context="item.context" size="sm" /></span>
    <span class="tt"><NuxtLink class="tlink" :to="link" :title="item.title">{{ item.title }}</NuxtLink><span v-if="isNew" class="new">nouveau</span></span>
    <span class="mt"><span class="wait" :class="{ long }" :title="`Attend depuis ${dur(item.waitedMin)}${long ? ' : ça commence à être long' : ''}`"><UIcon name="i-lucide-clock" class="size-3.5" aria-hidden="true" /> <span class="sr-only">attend depuis </span>{{ dur(item.waitedMin) }}</span></span>
    <span class="ac">
      <template v-if="blocked && canRetry"><CardRetryButton :task="item.task" size="sm" /></template>
      <UButton v-else :label="action" size="sm" color="neutral" variant="outline" :to="link" :aria-label="`${action} ${item.task}`" />
    </span>
    <span v-if="blocked" class="cs">
      <span class="pill-b"><UIcon :name="head?.waiting ? 'i-lucide-hourglass' : 'i-lucide-triangle-alert'" class="size-3.5" aria-hidden="true" />{{ head?.label }}</span>
      <span class="why">{{ cause }}</span>
      <span v-if="blocked.kind === 'delivery' && !head?.waiting" class="code">{{ blocked.reason }}</span>
    </span>
    <span v-else-if="waiting" class="cs"><span class="cta">{{ waiting.cta }}</span></span>
  </li>
</template>

<style scoped>
.row { display: grid; grid-template-columns: 14px 138px minmax(0, 1fr) auto auto; grid-template-areas: "note id title meta act"; align-items: center; gap: 2px 12px; padding: calc(var(--sk-density) * 7px) 12px calc(var(--sk-density) * 7px) 0; min-height: 46px; list-style: none; }
.row.blk, .row.dir { grid-template-areas: "note id title meta act" "note . cause cause cause"; }
.cta { color: var(--sk-ink); overflow-wrap: anywhere; }
.note { grid-area: note; }
.idc { grid-area: id; display: inline-flex; align-items: center; gap: 7px; min-width: 0; white-space: nowrap; }
.idc b { min-width: 0; overflow: hidden; text-overflow: ellipsis; font: 600 12px var(--sk-font-mono); letter-spacing: .02em; color: var(--sk-ink); }
.tt { grid-area: title; display: flex; align-items: center; min-width: 0; font-weight: var(--sk-title-weight); font-size: 14px; }
.new { flex: none; margin-left: 8px; padding: 0 7px; border-radius: 99px; background: var(--sk-accent); color: var(--sk-on-accent); font: 700 10px/16px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; }
.tlink { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: inherit; text-decoration: none; }
.tlink:hover { text-decoration: underline; text-underline-offset: 3px; }
.mt { grid-area: meta; display: inline-flex; align-items: center; justify-content: flex-end; font-size: 12px; }
.wait { display: inline-flex; align-items: center; gap: 4px; color: var(--sk-ink2); font-weight: 500; white-space: nowrap; }
.wait.long { color: color-mix(in oklab, var(--sk-human) 80%, var(--sk-ink)); font-weight: 700; }
.ac { grid-area: act; justify-self: end; }
.cs { grid-area: cause; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; min-width: 0; font-size: 12px; color: var(--sk-ink2); }
.why { color: var(--sk-bad); overflow-wrap: anywhere; }
.pill-b { display: inline-flex; align-items: center; gap: 4px; padding: 0 8px; border: 1px dashed var(--sk-bad); border-radius: 99px; color: var(--sk-bad); font-weight: 600; font-size: 12px; line-height: 18px; white-space: nowrap; }
.row.wt .why { color: var(--sk-ink2); }
.row.wt .pill-b { border-color: var(--sk-ink2); color: var(--sk-ink2); }
.code { padding: 0 6px; border-radius: calc(var(--sk-radius) - 1px); background: var(--sk-sunk); color: var(--sk-ink2); font: 11px/17px var(--sk-font-mono); }
.tlink { font-family: var(--sk-font-ui); }
html[data-skin="partition"] .tlink { font-family: var(--sk-font-display); font-size: 17px; }

html[data-skin="strip"] .row { background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); box-shadow: 0 1px 0 var(--sk-line); overflow: hidden; }
html[data-skin="strip"] .note { align-self: stretch; width: 4px; margin: calc(var(--sk-density) * -7px) 0; background: var(--sk-human); }
html[data-skin="strip"] .row.blk .note { background: var(--sk-bad); }
html[data-skin="partition"] .row { border-top: 1px solid var(--sk-line); padding-left: 2px; }
html[data-skin="partition"] .note { width: 13px; height: 9px; border-radius: 50%; transform: rotate(-22deg); background: var(--st-awaiting-verdict); }
html[data-skin="partition"] .row.blk .note { background: transparent; border: 1.6px solid var(--sk-bad); }
html[data-skin="strip"] .row.blk.wt .note { background: var(--sk-human); }
html[data-skin="partition"] .row.blk.wt .note { background: var(--st-awaiting-verdict); border: 0; }
@media (max-width: 640px) {
  .row, .row.blk { grid-template-columns: 14px minmax(0, 1fr) auto; grid-template-areas: "note id meta" "note title title" "note act act"; }
  .row.blk, .row.dir { grid-template-areas: "note id meta" "note title title" "note cause cause" "note act act"; }
  .ac { justify-self: start; }
}
</style>
