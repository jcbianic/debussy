<script setup lang="ts">
import { cardLink, type HCard } from "~/utils/home";

// Le cadrage le plus ancien du contexte : la prochaine chose à faire. L'action est un emplacement (`action`) :
// par défaut « Trancher » (lien profond vers le cadrage) ; la page y met le Go annulable (HomeGo).
const props = defineProps<{ item: HCard; isNew?: boolean }>();
const { contexts } = useConsole();
const ctxLabel = computed(() => contexts.value.find((c) => c.id === props.item.context)?.label ?? props.item.context);
const long = computed(() => props.item.sinceMin >= 60);
const effect = computed(() => props.item.framing?.fields.expectedEffect?.trim() ?? "");
</script>

<template>
  <article class="hero" aria-labelledby="home-hero-t">
    <div class="pave"><span class="pid">{{ item.task }}</span><span class="pctx">{{ ctxLabel }}</span></div>
    <div class="hbody">
      <p class="eyebrow"><span>Le plus ancien · à trancher</span><span v-if="item.framing" class="mono">v{{ item.framing.version }}</span><span v-if="isNew" class="new">nouveau</span></p>
      <h2 id="home-hero-t" class="htitle"><NuxtLink :to="cardLink(item.task, 'cadrage')" :title="item.title">{{ item.title }}</NuxtLink></h2>
      <p class="hmeta"><span class="wait" :class="{ long }" :title="long ? 'Ça commence à être long' : undefined">attend depuis {{ dur(item.sinceMin) }}</span></p>
      <p class="effect"><span class="lab">Effet attendu</span><q v-if="effect">{{ effect }}</q><span v-else class="mut">non indiqué</span></p>
    </div>
    <div class="hact">
      <slot name="action">
        <UButton label="Trancher" icon="i-lucide-gavel" size="lg" :to="cardLink(item.task, 'cadrage')" :aria-label="`Trancher ${item.task}`" />
      </slot>
    </div>
  </article>
</template>

<style scoped>
.hero { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: stretch; gap: 16px; background: var(--sk-human-bg); border: 1px solid color-mix(in oklab, var(--sk-human) 50%, transparent); border-radius: var(--sk-radius); overflow: hidden; }
html[data-skin="strip"] .hero { background: var(--st-awaiting-verdict); border-color: var(--sk-human); }
.pave { display: flex; flex-direction: column; justify-content: center; gap: 4px; padding: 14px 18px; min-width: 112px; background: var(--sk-human); color: var(--sk-human-on); }
html[data-skin="partition"] .pave { margin: 10px 0 10px 10px; border-radius: calc(var(--sk-radius) - 3px); }
.pid { font: 700 17px/1 var(--sk-font-mono); letter-spacing: .02em; }
.pctx { font: 600 11px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; opacity: .92; }
.hbody { display: flex; flex-direction: column; justify-content: center; gap: 5px; padding: 14px 0; min-width: 0; }
.hbody p, .htitle { margin: 0; }
.eyebrow { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; font: 600 11px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.new { flex: none; padding: 0 7px; border-radius: 99px; background: var(--sk-accent); color: var(--sk-on-accent); font: 700 10px/16px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; }
.htitle { font: var(--sk-title-weight) 22px/1.2 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.htitle a { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; color: inherit; text-decoration: none; }
.htitle a:hover { text-decoration: underline; text-underline-offset: 3px; }
.hmeta { font-size: 13px; }
.wait { color: var(--sk-ink2); font-weight: 500; white-space: nowrap; }
.wait.long { color: color-mix(in oklab, var(--sk-human) 80%, var(--sk-ink)); font-weight: 700; }
.effect { font-size: 13px; color: var(--sk-ink); }
.lab { margin-right: 8px; font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.mut { color: var(--sk-ink3); }
q { quotes: "\00ab\00a0" "\00a0\00bb"; }
.hact { display: flex; flex-direction: column; align-items: flex-end; justify-content: center; gap: 10px; padding: 14px 16px 14px 0; }
@media (max-width: 640px) {
  .hero { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .pave { flex-direction: row; align-items: baseline; gap: 12px; margin: 0 !important; border-radius: 0 !important; padding: 10px 14px; }
  .hbody { padding: 12px 14px 4px; }
  .hact { align-items: stretch; padding: 8px 14px 14px; }
  .htitle a { white-space: normal; }
}
</style>
