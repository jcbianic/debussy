<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";
import { reframing } from "~/utils/cards";

const props = defineProps<{ card: Card; detail: CardDetail }>();
const f = computed(() => props.card.framing?.fields);
const status = computed(() => props.card.framing?.status);
const statusLabel = { "awaiting-verdict": "attend un verdict", adjusting: "en ajustement", validated: "validé", rejected: "rejeté" } as const;
// Étape Cadrage et cadrage en ajustement : AIOps recadre, ce n'est plus « en ajustement » côté Director.
const rf = computed(() => reframing(props.card));
const statusColor = { "awaiting-verdict": "warning", adjusting: "neutral", validated: "success", rejected: "error" } as const;

// Un champ de périmètre est une liste de chemins si chaque entrée ressemble à un fichier ou un dossier.
const asList = (s: string) => s.split(/\s*[;\n]\s*|,\s+(?=[\w./`-]+[/.][\w])/).map((x) => x.replace(/^[-•]\s*/, "").trim()).filter(Boolean);
const looksPath = (items: string[]) => items.length > 0 && items.every((i) => /^[\w.@~-]*[/.][\w./@*~-]+$/.test(i.replace(/`/g, "")));
const scopeItems = computed(() => asList(f.value?.scope ?? ""));
const outItems = computed(() => asList(f.value?.outOfScope ?? ""));
const scopePaths = computed(() => looksPath(scopeItems.value));
const outPaths = computed(() => looksPath(outItems.value));
const problemCaps = computed(() => props.detail.evidence.captures.filter((c) => c.kind === "problem"));
const sessionLink = computed(() => (props.card.session ? `/sessions/${props.card.session}` : undefined));
</script>

<template>
  <div class="pane">
    <div v-if="f" class="framing">
      <header class="bar">
        <span class="ver mono">v{{ card.framing!.version }}</span>
        <UBadge v-if="rf" :label="L.tile.reframing.toLowerCase()" color="neutral" variant="subtle" :ui="{ leadingIcon: 'animate-spin motion-reduce:animate-none' }" leading-icon="i-lucide-loader-circle" role="status" />
        <UBadge v-else :label="statusLabel[status!]" :color="statusColor[status!]" variant="subtle" />
        <span v-if="f.trigger" class="trig">Déclencheur : {{ f.trigger }}</span>
      </header>

      <section v-if="f.notUnderstood" class="unsure" aria-labelledby="fr-nu">
        <h3 id="fr-nu"><UIcon name="i-lucide-circle-help" class="ic" />Ce que je n'ai pas compris</h3>
        <p>{{ f.notUnderstood }}</p>
      </section>

      <section class="decide" aria-label="Ce que tu décides">
        <div v-if="f.problem" class="blk"><h3>Problème</h3><p>{{ f.problem }}</p></div>
        <div v-if="f.change" class="blk"><h3>Changement</h3><p>{{ f.change }}</p></div>
        <div v-if="f.expectedEffect" class="blk"><h3>Effet attendu</h3><p>{{ f.expectedEffect }}</p></div>
      </section>

      <section v-if="f.scope || f.outOfScope" class="bounds" aria-label="Périmètre">
        <div v-if="f.scope" class="in">
          <h3><UIcon name="i-lucide-square-check" class="ic ok" />Dans le périmètre</h3>
          <ul v-if="scopeItems.length > 1 || scopePaths" :class="{ paths: scopePaths }"><li v-for="s in scopeItems" :key="s" :class="{ mono: scopePaths }">{{ s }}</li></ul>
          <p v-else>{{ f.scope }}</p>
        </div>
        <div v-if="f.outOfScope" class="out">
          <h3><UIcon name="i-lucide-square-minus" class="ic" />Hors périmètre</h3>
          <ul v-if="outItems.length > 1 || outPaths" :class="{ paths: outPaths }"><li v-for="s in outItems" :key="s" :class="{ mono: outPaths }">{{ s }}</li></ul>
          <p v-else>{{ f.outOfScope }}</p>
        </div>
      </section>

      <section v-if="f.evidence || detail.evidence.journal.length" class="proofs" aria-labelledby="fr-pr">
        <h3 id="fr-pr">Preuves du problème</h3>
        <p>{{ f.evidence }}</p>
        <div v-if="problemCaps.length" class="caps"><CardCapture v-for="c in problemCaps" :key="c.id" :capture="c" /></div>
        <ul v-if="detail.evidence.journal.length" class="jr">
          <li v-for="j in detail.evidence.journal" :key="j.id"><span class="mono id">{{ j.id }}</span><span class="at num">{{ j.at }}</span><span class="tx">{{ j.text }}</span></li>
        </ul>
      </section>

      <section v-if="f.risk" class="foot"><div class="blk"><h3>Risque</h3><p>{{ f.risk }}</p></div></section>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-pen-line" class="big" />
      <p class="t">Le cadrage est en cours de rédaction par <template v-if="card.session">la session <span class="mono">{{ card.session }}</span></template><template v-else>une session</template>.</p>
      <p class="s">Il apparaîtra ici dès qu'il attendra ton verdict.</p>
      <UButton v-if="sessionLink" :to="sessionLink" label="Voir la session" icon="i-lucide-log-in" color="neutral" variant="outline" size="sm" />
    </div>
  </div>
</template>

<style scoped>
.framing { display: flex; flex-direction: column; gap: 28px; }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; font-size: 13px; color: var(--sk-ink2); }
.ver { color: var(--sk-ink3); font-weight: 600; }
.trig { color: var(--sk-ink2); }
h3 { margin: 0 0 6px; display: flex; align-items: center; gap: 7px; font: 600 13px/1.2 var(--sk-font-ui); color: var(--sk-ink2); }
html[data-skin="partition"] h3 { font: italic 500 16px/1.2 var(--sk-font-display); color: var(--sk-ink); }
p { margin: 0; font-size: 14.5px; line-height: 1.6; text-wrap: pretty; }
.ic { width: 15px; height: 15px; flex: none; color: var(--sk-ink3); }
.ic.ok { color: var(--sk-ok); }
.unsure { padding: 14px 16px; border: 1px solid var(--sk-human); border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-human) 9%, var(--sk-surface)); max-width: 75ch; }
.unsure h3 { color: var(--sk-human); }
.unsure .ic { color: var(--sk-human); }
.decide { display: flex; flex-direction: column; gap: 22px; max-width: 72ch; }
.bounds { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 0 32px; border-top: 1px solid var(--sk-line); border-bottom: 1px solid var(--sk-line); }
.bounds > div { padding: 18px 0; min-width: 0; }
.bounds > div + div { border-top: 1px solid var(--sk-line); }
@media (min-width: 700px) { .bounds > div + div { border-top: 0; padding-left: 32px; border-left: 1px solid var(--sk-line); } .bounds { gap: 0; } }
.out p, .out li { color: var(--sk-ink2); }
ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 5px; font-size: 14px; line-height: 1.5; }
ul:not(.paths) { list-style: disc; padding-left: 18px; }
ul.paths li { font-size: 12.5px; overflow-wrap: anywhere; }
.proofs { display: flex; flex-direction: column; gap: 14px; }
.proofs p { max-width: 70ch; }
.caps { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 22px; }
ul.jr { margin: 0; padding: 0; list-style: none; }
.jr li { display: grid; grid-template-columns: 90px 120px minmax(0, 1fr); gap: 12px; padding: 7px 0; border-top: 1px solid var(--sk-line); font-size: 13.5px; align-items: baseline; }
.jr li:last-child { border-bottom: 1px solid var(--sk-line); }
.jr .id { font-size: 12px; color: var(--sk-ink2); } .jr .at { font-size: 12.5px; color: var(--sk-ink3); }
@media (max-width: 640px) { .jr li { grid-template-columns: 1fr; gap: 2px; } }
.foot { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 22px 32px; }
.foot p { color: var(--sk-ink2); font-size: 14px; max-width: 65ch; }
.empty { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; padding: 36px 4px; max-width: 60ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { font-size: 15px; font-weight: 500; }
.empty .s { color: var(--sk-ink3); font-size: 13.5px; margin-bottom: 8px; }
</style>
