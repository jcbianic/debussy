<script setup lang="ts">
// Le halo d'une famille dans une colonne : un rail violet à gauche, la mère (la tuile méta compacte dans sa colonne, son reflet pointillé dans les
// autres) puis les enfants de cette colonne, des CardTile ordinaires. Le bandeau qui relie les colonnes est FamilyBand ; le compte vient de utils/family.ts.
import type { Card } from "~/data/types";
import { shortMinutes } from "~/utils/boardModel";
import { type FamilyBlock, familyProgressText, familySegments, familyTag, familyWaitingText } from "~/utils/family";
// `dimmed` : les cartes grisées par le filtre d'un superviseur (SUP-16), comme dans BoardColumn.
const props = defineProps<{ family: FamilyBlock; dimmed?: Set<string> }>();
const dim = (c: Card) => props.dimmed?.has(c.task) || undefined;
const mother = computed(() => props.family.mother);
const tag = computed(() => familyTag(mother.value.task));
const to = computed(() => `/board/tasks/${mother.value.task}`);
const progress = computed(() => familyProgressText(props.family.done, props.family.total));
const waiting = computed(() => familyWaitingText(props.family.waiting));
const segs = computed(() => familySegments(props.family));
</script>

<template>
  <section class="fam" :aria-label="`Famille ${tag} : ${mother.title}`">
    <div class="gh">
      <UIcon name="i-lucide-git-fork" class="size-3.5" aria-hidden="true" />famille {{ tag }}
      <span class="r num">{{ family.children.length }} sur {{ family.total }} ici</span>
    </div>

    <!-- le reflet : une ligne pointillée qui ouvre le halo, avec un lien vers la mère -->
    <article v-if="family.ghost" class="card ghost" :aria-label="`Reflet de la carte mère ${tag}`">
      <NuxtLink class="row" :to="to" :title="mother.title"><span class="tl">{{ tag }} · {{ mother.title }}</span><span class="chip num">{{ family.done }}/{{ family.total }}</span></NuxtLink>
    </article>

    <!-- la mère réelle, la tuile méta compacte -->
    <article v-else class="card mom">
      <div class="band"><UIcon name="i-lucide-git-fork" class="size-3.5" aria-hidden="true" /><b>Méta · mère de {{ family.total }}</b><span class="age num">{{ shortMinutes(mother.sinceMin) }}</span></div>
      <h3 class="title"><NuxtLink :to="to" :title="mother.title">{{ mother.title }}</NuxtLink></h3>
      <div class="prog">
        <span class="segs" role="img" :aria-label="progress"><i v-for="(g, i) in segs" :key="i" :data-s="g" /></span>
        <b class="num">{{ progress }}</b>
      </div>
      <p v-if="waiting" class="msg"><b>{{ waiting }}</b></p>
      <p class="sk"><span class="id">{{ mother.task }}</span><span>méta · pas de Go</span></p>
      <div class="foot"><NuxtLink class="cell" :to="to"><UIcon name="i-lucide-arrow-up-right" class="size-3.5" aria-hidden="true" />Ouvrir</NuxtLink></div>
    </article>

    <ul v-if="family.children.length" class="list" role="list">
      <li v-for="c in family.children" :key="c.task"><CardTile :card="c" :dim="dim(c)" /></li>
    </ul>
  </section>
</template>

<style scoped>
.fam { --fam: #6a4bc4; position: relative; display: flex; flex-direction: column; gap: 6px; margin: 0 -4px; padding: 8px 8px 8px 14px; border: 2px solid var(--fam); border-radius: 10px; background: color-mix(in oklab, var(--fam) 9%, var(--sk-sunk)); }
.fam::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px; background: var(--fam); border-radius: 8px 0 0 8px; }
.gh { display: flex; align-items: center; gap: 7px; padding: 0 2px; color: var(--fam); font: 700 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; }
.gh .r { margin-left: auto; text-transform: none; letter-spacing: 0; font: 600 11.5px var(--sk-font-ui); color: var(--sk-ink2); white-space: nowrap; }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.card { position: relative; display: flex; flex-direction: column; gap: 7px; padding: 10px 12px; color: var(--sk-ink); background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); box-shadow: 0 1px 0 var(--sk-line); overflow: hidden; }
/* le reflet de la mère */
.ghost { padding: 6px 8px 6px 10px; border: 1.5px dashed var(--fam); background: color-mix(in oklab, var(--fam) 6%, var(--sk-raised)); box-shadow: none; }
.row { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 8px; color: var(--sk-ink); text-decoration: none; }
.tl { font: 600 13px var(--sk-font-ui); white-space: nowrap; text-overflow: ellipsis; overflow: hidden; }
.chip { padding: 0 7px; border: 1px solid var(--fam); border-radius: 99px; color: var(--fam); font: 600 11px var(--sk-font-mono); white-space: nowrap; }
.row:hover .tl { text-decoration: underline; }
/* la mère réelle */
.mom .band { display: flex; align-items: center; gap: 7px; min-height: 30px; margin: -10px -12px 0; padding: 4px 10px 4px 12px; border-bottom: 1px dashed var(--sk-line2); background: repeating-linear-gradient(135deg, transparent 0 6px, color-mix(in oklab, var(--sk-ink) 5%, transparent) 6px 12px); color: var(--sk-ink2); font-size: 12px; }
.mom .band b { font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; white-space: nowrap; }
.age { margin-left: auto; font-size: 11.5px; opacity: .85; white-space: nowrap; }
.title { margin: 0; font: 600 14.5px/1.3 var(--sk-font-ui); letter-spacing: -.01em; text-wrap: balance; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.title a { color: var(--sk-ink); text-decoration: none; } .title a:hover { text-decoration: underline; }
.prog { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--sk-ink2); } .prog .segs { flex: 1; } .prog b { color: var(--sk-ink); white-space: nowrap; }
.segs { display: flex; gap: 3px; min-width: 0; } .segs i { flex: 1; height: 7px; min-width: 14px; border-radius: 2px; background: var(--sk-line); display: block; }
.segs i[data-s="done"] { background: var(--sk-ok); } .segs i[data-s="you"] { background: var(--sk-human); }
.msg { margin: 0; padding: 5px 9px; border-left: 3px solid var(--sk-human); border-radius: 0 3px 3px 0; background: color-mix(in oklab, var(--sk-human) 13%, transparent); font-size: 12.5px; line-height: 1.38; }
.sk { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 3px 10px; font-size: 11px; line-height: 1.3; color: var(--sk-ink3); min-width: 0; } .sk .id { font-family: var(--sk-font-mono); letter-spacing: .04em; }
.foot { display: flex; margin: 3px -12px -10px; border-top: 1px solid var(--sk-line); background: var(--sk-surface); }
.cell { flex: 1 1 0; min-height: 36px; display: inline-flex; align-items: center; justify-content: center; gap: 5px; padding: 4px 8px; color: var(--sk-ink2); font: 600 12px var(--sk-font-ui); text-decoration: none; }
.cell:hover { color: var(--sk-ink); }
.cell:focus-visible, .title a:focus-visible, .row:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
@media (max-width: 480px) { .cell { min-height: 42px; } }
</style>
