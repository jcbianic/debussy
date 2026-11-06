<script setup lang="ts">
// Le bandeau violet d'une famille : il passe au-dessus des colonnes qui tiennent un enfant de la carte mère (la grille de la page lui donne ses
// colonnes, utils/family.ts familySpans) et dit son nom, l'avancement et ce qui attend le Directeur. Sur téléphone il reste collé au bord gauche
// de la vue quand on fait défiler les colonnes.
import { type FamilySpan, familyPillText, familyProgressText, familySegments, familyTag } from "~/utils/family";
const props = defineProps<{ span: FamilySpan }>();
const progress = computed(() => familyProgressText(props.span.done, props.span.total));
const pill = computed(() => familyPillText(props.span.waiting));
const segs = computed(() => familySegments(props.span));
const to = computed(() => `/board/tasks/${props.span.mother.task}`);
</script>

<template>
  <div class="band" role="group" :aria-label="`Famille ${familyTag(span.mother.task)} : ${span.mother.title}`">
    <div class="in">
      <div class="who">
        <span class="tag"><UIcon name="i-lucide-git-fork" class="size-3.5" aria-hidden="true" />famille {{ familyTag(span.mother.task) }}</span>
        <NuxtLink class="nm" :to="to" :title="span.mother.title">{{ span.mother.title }}</NuxtLink>
      </div>
      <span class="segs" role="img" :aria-label="progress"><i v-for="(g, i) in segs" :key="i" :data-s="g" /></span>
      <b class="n num">{{ progress }}</b>
      <span v-if="pill" class="pill"><span class="pip" />{{ pill }}</span>
    </div>
  </div>
</template>

<style scoped>
.band { --fam: #6a4bc4; position: relative; z-index: 1; min-height: 46px; padding: 6px 12px 6px 16px; margin-bottom: -6px; border: 2px solid var(--fam); border-bottom: 0; border-radius: 10px 10px 0 0; background: color-mix(in oklab, var(--fam) 13%, var(--sk-surface)); }
/* les deux montants qui descendent jusqu'aux colonnes, comme un cadre ouvert par le bas */
.band::after { content: ""; position: absolute; left: -2px; right: -2px; bottom: -6px; height: 6px; border-left: 2px solid var(--fam); border-right: 2px solid var(--fam); }
.in { display: flex; align-items: center; gap: 12px; width: 100%; min-width: 0; }
.who { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1; }
.tag { display: inline-flex; align-items: center; gap: 6px; color: var(--fam); font: 700 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; white-space: nowrap; }
.nm { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--sk-ink); font-weight: 600; font-size: 13px; text-decoration: none; }
.nm:hover { text-decoration: underline; } .nm:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.segs { display: flex; gap: 3px; width: 92px; flex: none; } .segs i { flex: 1; height: 7px; min-width: 14px; border-radius: 2px; background: var(--sk-line); display: block; }
.segs i[data-s="done"] { background: var(--sk-ok); } .segs i[data-s="you"] { background: var(--sk-human); }
.n { font-size: 12px; font-weight: 600; color: var(--sk-ink); white-space: nowrap; }
.pill { display: inline-flex; align-items: center; gap: 5px; padding: 1px 8px 1px 6px; border-radius: 99px; background: color-mix(in oklab, var(--sk-human) 88%, black); color: var(--sk-human-on); font: 700 11.5px var(--sk-font-ui); white-space: nowrap; }
.pip { width: 7px; height: 7px; border-radius: 99px; background: #fff; box-shadow: 0 0 0 3px rgb(255 255 255 / .28); }
/* téléphone : le contenu reste collé au bord gauche de la vue, sur deux lignes, sans le nom (la mère a son titre dans le halo) */
@media (max-width: 480px) { .in { position: sticky; left: 12px; width: calc(100vw - 76px); flex-wrap: wrap; gap: 6px 10px; } .who { flex: none; } .nm { display: none; } .segs { width: 64px; } }
</style>
