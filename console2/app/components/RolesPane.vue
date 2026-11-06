<script setup lang="ts">
import type { RolesBoardView } from "../../contract-guildery/roles";
import { STATE_LABELS, boardSummary, notWiredNote, roleDetail, roleTiers, stateGlyph } from "~/utils/roles";
import type { CellKind } from "~/utils/roles";
// Réglages › Rôles et modèles (variante C3) : le modèle, l'effort, le budget, le skill et l'état de chacun des rôles de session, pour l'instance
// (le template) et pour chaque board, avec la source de chaque valeur. Lecture seule : rien ne s'écrit d'ici, l'emplacement en pointillés attend les réglages.
// En démo, le même rendu sur un exemple (bandeau « exemple ») ; branchée sur un cœur, seulement ce qu'il sert.
const { view, error, live } = useRoles();

const onlyDeviations = ref(false);
const picked = ref("");
const selected = computed(() => {
  const roles = view.value?.roles ?? [];
  return roles.some((r) => r.key === picked.value) ? picked.value : (roles.find((r) => r.key === "build") ?? roles[0])?.key ?? "";
});
const tiers = computed(() => (view.value ? roleTiers(view.value, onlyDeviations.value) : []));
const detail = computed(() => (view.value && selected.value ? roleDetail(view.value, selected.value) : null));
const selectedRole = computed(() => view.value?.roles.find((r) => r.key === selected.value));

// Une teinte par board, dans l'ordre : Self, puis les fichiers de l'instance.
const TINTS = ["var(--sk-accent)", "var(--sk-human)", "var(--sk-info)"];
const tint = (i: number) => TINTS[i % TINTS.length]!;
const tintOf = (id: string) => tint(Math.max(0, view.value?.boards.findIndex((b) => b.id === id) ?? 0));
const boardNote = (b: RolesBoardView) => {
  if (b.faults.length) return `${b.faults.join(" · ")} Fichier : `;
  if (b.summary.fields + b.summary.disabled + b.summary.reenabled) return "Modifié dans ";
  return "";
};
const notWired = computed(() => (view.value ? notWiredNote(view.value) : null));
const cols = computed(() => ({ gridTemplateColumns: `repeat(${view.value?.boards.length ?? 3}, 1fr)` }));
const STATE_ORDER = ["inherit", "over", "off", "offInh", "re"] as const;
const LEGEND = STATE_ORDER.map((s) => ({ state: s, glyph: stateGlyph(s), label: STATE_LABELS[s] }));
const CELL_CLASS: Record<CellKind, string> = { template: "tpl", inherit: "inh", over: "ovc", na: "offc", off: "offc", re: "ovc rec" };
</script>

<template>
  <section class="rp" aria-label="Rôles et modèles">
    <p v-if="!live" class="mock"><b>Exemple</b><span>Aucun cœur n'est branché : ces rôles, modèles, budgets et surcharges sont des données de démonstration, pas celles d'une instance.</span></p>

    <section class="intro">
      <h2>Rôles et modèles</h2>
      <p class="lead">Un <b>profil de session est un rôle</b> du moteur (<span class="mono">build</span>, <span class="mono">review</span>, <span class="mono">grill</span>…) : il fixe le modèle, l'effort, le budget et le skill de chaque session lancée sous ce nom. Lecture seule : l'instance est le <b>template</b> ; chaque board en hérite ou le surcharge, ou désactive le rôle.</p>
      <div v-if="view" class="perm"><span class="chip soft">Permission</span><code>{{ view.permission }}</code><span>pour les {{ view.roles.length }} rôles, sans exception.</span></div>
    </section>

    <p v-if="error && view" class="err" role="alert">La dernière lecture a échoué : {{ error }}</p>

    <div v-if="!view && !error" class="lead" role="status">Lecture des rôles…</div>
    <div v-else-if="!view" class="st empty" role="alert">
      <div class="t"><span class="chip soft">Aucun rôle lu</span></div>
      <b>Le cœur ne sert pas encore les rôles</b>
      <p>{{ error }}</p>
      <p>Rien n'est affiché plutôt qu'une valeur inventée. Les rôles vivent dans <code>operating/model-policy.json</code> et <code>guildery.conf</code>.</p>
    </div>

    <template v-else>
      <div class="tpl"><b>Template · instance</b><div class="fl"><span>modèle</span><span>effort</span><span>budget</span><span>skill</span><span>actif</span></div><span>Un board hérite de chaque champ ou le surcharge, et peut désactiver le rôle.</span></div>

      <div class="who">
        <div v-for="(b, i) in view.boards" :key="b.id" class="wb" :class="{ none: !(b.summary.fields + b.summary.disabled + b.summary.reenabled) && !b.faults.length }">
          <span class="n"><i class="dot" :style="{ background: tint(i) }" />{{ b.label }}<span v-if="b.wired" class="chip ok">câblé</span><span v-else class="chip warn" :title="b.why ?? b.status ?? undefined">non câblé</span></span>
          <p>
            <b>{{ boardSummary(b) }}</b>
            <template v-if="boardNote(b)">. {{ boardNote(b) }}<code>{{ b.file }}</code></template>
            <template v-else-if="b.file">. Suit le template : aucun bloc <code>roles</code> dans <code>{{ b.file }}</code>.</template>
            <template v-else>. Suit le template : pas de <code>contexts/{{ b.id }}.json</code>.</template>
          </p>
        </div>
      </div>

      <div class="tools">
        <div class="lgd" aria-label="Légende"><span v-for="l in LEGEND" :key="l.state"><i class="d" :class="l.state" aria-hidden="true">{{ l.glyph }}</i>{{ l.label }}</span></div>
        <USwitch v-model="onlyDeviations" label="Écarts au template seulement" size="sm" />
      </div>

      <div class="md">
        <div class="list" role="group" aria-label="Rôles de session">
          <div class="lh"><span>Rôle</span><span>Skill</span><span>Modèle · effort</span><div class="bs" :style="cols"><span v-for="b in view.boards" :key="b.id" :title="b.label">{{ b.label.slice(0, 4) }}</span></div></div>
          <p v-if="!tiers.length" class="none-row">Aucun écart au template : chaque rôle hérite de chaque champ.</p>
          <template v-for="t in tiers" :key="t.label">
            <div class="tg2">{{ t.label }}<span v-if="t.id" class="id">{{ t.id }}</span></div>
            <button v-for="r in t.rows" :key="r.key" type="button" class="lr" :class="{ sel: r.key === selected, ioff: !r.enabled }" :aria-pressed="r.key === selected" @click="picked = r.key">
              <span class="nm"><b>{{ r.key }}</b><small>{{ r.dept ?? "—" }}{{ r.enabled ? "" : " · désactivé par le template" }}</small></span>
              <span class="sk"><span class="skill" :class="{ none: r.skill.none }"><i v-if="!r.skill.none" />{{ r.skill.text }}</span></span>
              <span class="me">{{ r.model }} · {{ r.effort }}</span>
              <span class="dots" :style="cols"><i v-for="d in r.dots" :key="d.board" class="d" :class="d.state" :title="d.title" role="img" :aria-label="d.title">{{ d.glyph }}</i></span>
            </button>
          </template>
        </div>

        <aside v-if="detail && selectedRole" class="det" aria-label="Détail du rôle">
          <div class="dh">
            <div class="t"><b>{{ detail.key }}</b><span v-if="detail.dept" class="chip soft">{{ detail.dept }}</span><span class="chip">modèle {{ detail.model }}</span></div>
            <small>{{ selectedRole.session ? "Résolution champ par champ : le template, puis chaque board." : "Pas une session : son modèle est lu par bin/tick. Résolution champ par champ : le template, puis chaque board." }}</small>
          </div>
          <div class="rt"><div class="rg">
            <div class="f" />
            <div v-for="c in detail.columns" :key="c.id" class="h" :class="{ tp: c.id === 'template' }">
              <span><i v-if="c.id !== 'template'" class="dot" :style="{ background: tintOf(c.id) }" />{{ c.label }}</span><span class="stt">{{ c.status }}</span>
            </div>
            <template v-for="row in detail.rows" :key="row.field">
              <div class="f">{{ row.label }}</div>
              <div v-for="cell in row.cells" :key="cell.column" :class="CELL_CLASS[cell.kind]" :title="cell.source">
                <template v-if="cell.kind === 'na'"><span class="v">—</span><span class="s">sans objet</span></template>
                <template v-else-if="cell.kind === 'off'"><span class="big">{{ cell.glyph }} {{ cell.text }}</span><span class="s">{{ cell.caption }}</span></template>
                <template v-else>
                  <span class="v">{{ cell.glyph ? `${cell.glyph} ` : "" }}{{ cell.text }}</span>
                  <span v-if="cell.sub" class="s">{{ cell.sub }}</span>
                  <span class="s src">{{ cell.kind === "template" ? cell.source : cell.caption }}</span>
                </template>
                <span v-for="m in cell.marks" :key="m" class="s mk">{{ m }}</span>
              </div>
            </template>
          </div></div>
          <div class="mean">
            <div v-for="m in detail.meaning" :key="m.board"><span class="chip"><i class="dot" :style="{ background: tintOf(m.board) }" />{{ m.label }}</span><span>{{ m.text }}</span></div>
          </div>
          <div class="slotbox"><i class="slot" aria-hidden="true" /><span><b>Emplacement des réglages à venir.</b> Chaque cellule du tableau, template ou board, accueillera son contrôle ici, sans changer la page. Aujourd'hui : modifié dans <code>operating/model-policy.json</code>, <code>guildery.conf</code> ou <code>contexts/&lt;id&gt;.json</code>.</span></div>
        </aside>
      </div>

      <div class="foot">
        <span>Au lancement : <span class="mono">--model</span> / <span class="mono">--effort</span> d'abord, puis le lanceur (budget), puis la surcharge du board (seulement si un lancement passe ce board), puis le template (<code>workers.json</code> pour build, <code>guildery.conf</code>, <code>operating/model-policy.json</code>). Le skill n'est pas appliqué : il est validé et affiché, rien de plus.</span>
        <span v-if="notWired">{{ notWired }}</span>
        <span>Hors liste : <span class="mono">governor</span> et <span class="mono">dept-*</span> n'ont pas de clé de rôle : leur modèle n'est pas réglé ici. <span class="mono">—</span> : aucun département déclaré dans operating/workflows.json.</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rp { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
h2 { margin: 0; font: var(--sk-title-weight) 18px/1.2 var(--sk-font-display); }
.mono, code { font-family: var(--sk-font-mono); }
.lead { margin: 0; max-width: 84ch; color: var(--sk-ink2); font-size: 14px; } .lead b { color: var(--sk-ink); }
.intro { display: flex; flex-direction: column; gap: 10px; }
.err { margin: 0; font-size: 12.5px; color: var(--sk-bad); }
.mock { margin: 0; display: flex; gap: 10px; align-items: flex-start; padding: 8px 12px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); font-size: 12px; color: var(--sk-ink2); background: color-mix(in oklab, var(--sk-human-bg) 40%, transparent); }
.mock b { font: 700 10.5px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-human); padding-top: 1px; white-space: nowrap; }
.perm { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 12.5px; color: var(--sk-ink2); } .perm code { font-size: 12px; color: var(--sk-ink); }
.chip { display: inline-flex; align-items: center; gap: 6px; height: 22px; padding: 0 8px; border-radius: 99px; border: 1px solid var(--sk-line); background: var(--sk-sunk); font: 600 12px/1 var(--sk-font-ui); white-space: nowrap; }
.chip .dot { width: 8px; height: 8px; border-radius: 99px; }
.chip.soft { background: transparent; color: var(--sk-ink2); font-weight: 500 }
.chip.warn { background: var(--sk-human-bg); border-color: transparent; color: var(--sk-human); }
.chip.ok { color: var(--sk-ok); background: transparent; }
.tpl { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; padding: 9px 12px; background: var(--sk-sunk); border-radius: var(--sk-radius); font-size: 12.5px; color: var(--sk-ink2); }
.tpl b { font: 600 10.5px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink); }
.tpl .fl { display: flex; gap: 5px; flex-wrap: wrap; } .tpl .fl span { font: 11.5px var(--sk-font-mono); padding: 2px 7px; border: 1px solid var(--sk-line2); border-radius: 99px; background: var(--sk-surface); }
.who { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.wb { background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); padding: 10px 12px; display: flex; flex-direction: column; gap: 4px; }
.wb.none { background: transparent; border-style: dashed; }
.wb .n { display: flex; gap: 7px; align-items: center; font-weight: 600; font-size: 14px; flex-wrap: wrap; } .wb .dot { width: 9px; height: 9px; border-radius: 99px; }
.wb p { margin: 0; font-size: 12.5px; color: var(--sk-ink2); } .wb code { font-size: 11.5px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.tools { display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap; align-items: center; }
.lgd { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12px; color: var(--sk-ink2); align-items: center; } .lgd span { display: inline-flex; gap: 6px; align-items: center; }
.d { width: 20px; height: 20px; border-radius: 99px; display: grid; place-items: center; font: 700 11px/1 var(--sk-font-mono); font-style: normal; flex: none; }
.lgd .d { width: 16px; height: 16px; font-size: 9px; }
.d.inherit { color: var(--sk-line2); border: 1.5px solid var(--sk-line); }
.d.over { background: var(--sk-accent); color: var(--sk-on-accent); }
.d.off { border-radius: 4px; color: var(--sk-ink2); border: 1px solid var(--sk-ink3); background: repeating-linear-gradient(135deg, transparent 0 3px, color-mix(in oklab, var(--sk-ink3) 45%, transparent) 3px 4px), var(--sk-sunk); }
.d.offInh { border-radius: 4px; color: var(--sk-ink3); border: 1px dashed var(--sk-line2); background: var(--sk-sunk); }
.d.re { color: var(--sk-ok); border: 1.5px solid var(--sk-ok); }
.md { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr); gap: 20px; align-items: start; }
.list { display: flex; flex-direction: column; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; }
.lh, .lr { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.1fr) minmax(0, .9fr) 96px; gap: 10px; align-items: center; padding: 7px 12px; }
.lh { font: 600 10px var(--sk-font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--sk-ink3); background: var(--sk-surface); border-bottom: 1px solid var(--sk-line); }
.lh .bs { display: grid; text-align: center; letter-spacing: 0; font-size: 9px; }
.none-row { margin: 0; padding: 12px; font-size: 12.5px; color: var(--sk-ink3); }
.tg2 { padding: 5px 12px; font: 600 10px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); background: var(--sk-sunk); border-top: 1px solid var(--sk-line); border-bottom: 1px solid var(--sk-line); display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }
.tg2:first-of-type { border-top: 0; }
.tg2 .id { font: 600 11px var(--sk-font-mono); text-transform: none; letter-spacing: 0; color: var(--sk-ink); }
.lr { width: 100%; border: 0; border-top: 1px solid var(--sk-line); background: transparent; color: inherit; text-align: left; font-size: 12.5px; min-height: 40px; cursor: pointer; }
.tg2 + .lr { border-top: 0; }
.lr:hover { background: var(--sk-surface); }
.lr:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.lr .nm b { font: 600 12.5px var(--sk-font-mono); display: block; overflow-wrap: anywhere; } .lr .nm small { font-size: 11px; color: var(--sk-ink3); }
.lr .me { font: 11.5px var(--sk-font-mono); color: var(--sk-ink2); line-height: 1.3; }
.lr.sel { background: var(--ov-bg, color-mix(in oklab, var(--sk-accent) 10%, var(--sk-raised))); box-shadow: inset 3px 0 0 var(--sk-accent); }
.lr.ioff .nm b, .lr.ioff .me { color: var(--sk-ink3); }
.lr.ioff { background: repeating-linear-gradient(135deg, transparent 0 6px, color-mix(in oklab, var(--sk-ink3) 12%, transparent) 6px 7px); }
.skill { display: inline-flex; align-items: center; gap: 5px; font: 600 11.5px var(--sk-font-mono); color: var(--sk-ink); max-width: 100%; overflow-wrap: anywhere; }
.skill i { width: 9px; height: 9px; flex: none; border: 1.5px solid var(--sk-accent); border-radius: 2px; transform: rotate(45deg); }
.skill.none { font: italic 500 12px var(--sk-font-ui); color: var(--sk-ink3); }
.dots { display: grid; justify-items: center; }
.det { display: flex; flex-direction: column; gap: 12px; position: sticky; top: 64px; min-width: 0; }
.dh { display: flex; flex-direction: column; gap: 3px; } .dh .t { display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; } .dh b { font: 600 18px var(--sk-font-mono); }
.dh small { font-size: 12px; color: var(--sk-ink3); }
.rt { background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; }
.rg { display: grid; grid-template-columns: 60px repeat(4, minmax(0, 1fr)); }
.rg > div { padding: 7px 8px; border-top: 1px solid var(--sk-line); border-left: 1px solid var(--sk-line); min-width: 0; font-size: 12px; display: flex; flex-direction: column; gap: 2px; overflow-wrap: anywhere; }
.rg > div.f { border-left: 0; padding-right: 2px; font: 600 9.5px var(--sk-font-mono); text-transform: uppercase; color: var(--sk-ink3); justify-content: center; }
.rg > div.h { border-top: 0; background: var(--sk-surface); font: 600 10px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink2); gap: 3px; }
.rg > div.h.tp { box-shadow: inset 0 3px 0 var(--sk-ink2); }
.h .dot { display: inline-block; width: 7px; height: 7px; border-radius: 99px; margin-right: 4px; }
.h .stt { font: 600 10px var(--sk-font-ui); letter-spacing: 0; text-transform: none; color: var(--sk-ink3); }
.rg .v { font: 12px var(--sk-font-mono); } .rg .s { font: 10px var(--sk-font-mono); color: var(--sk-ink3); }
.rg .mk { font-style: italic; }
.rg .inh { color: var(--sk-ink3); } .rg .inh .v { color: var(--sk-ink2); } .rg .inh .src::before { content: "↑ "; }
.rg .ovc { background: var(--ov-bg, color-mix(in oklab, var(--sk-accent) 10%, var(--sk-raised))); box-shadow: inset 3px 0 0 var(--sk-accent); } .rg .ovc .v { font-weight: 700; color: var(--sk-accent); } .rg .ovc .s { color: var(--sk-accent); }
.rg .offc { background: repeating-linear-gradient(135deg, transparent 0 5px, color-mix(in oklab, var(--sk-ink3) 22%, transparent) 5px 6px), var(--sk-sunk); color: var(--sk-ink3); }
.rg .offc .v { color: var(--sk-ink3); } .rg .offc .big { font: 700 11.5px var(--sk-font-ui); color: var(--sk-ink2); }
.rg .rec { box-shadow: inset 3px 0 0 var(--sk-ok); } .rg .rec .v, .rg .rec .s { color: var(--sk-ok); } .rg .rec .v { font-weight: 700; }
.mean { display: flex; flex-direction: column; gap: 8px; }
.mean > div { display: grid; grid-template-columns: auto 1fr; gap: 4px 10px; font-size: 12.5px; color: var(--sk-ink2); align-items: start; }
.mean .chip { height: 20px; font-size: 11px; }
.slotbox { display: flex; gap: 10px; align-items: flex-start; border: 1.5px dashed var(--sk-line2); border-radius: var(--sk-radius); padding: 10px 12px; font-size: 12px; color: var(--sk-ink3); }
.slotbox b { color: var(--sk-ink2); } .slotbox code { font-size: 11px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.slot { display: inline-block; width: 14px; height: 14px; border: 1.5px dashed var(--sk-line2); border-radius: 3px; flex: none; }
.foot { font-size: 12.5px; color: var(--sk-ink3); display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--sk-line); padding-top: 12px; } .foot code { font-size: 11.5px; color: var(--sk-ink2); }
.st { background: var(--sk-raised); border: 1px dashed var(--sk-line); border-radius: var(--sk-radius); padding: 14px; display: flex; flex-direction: column; align-items: flex-start; gap: 8px; font-size: 13px; max-width: 520px; }
.st .t { display: flex; gap: 8px; align-items: center; } .st b { font-size: 13.5px; } .st p { margin: 0; color: var(--sk-ink2); font-size: 12.5px; overflow-wrap: anywhere; } .st code { font-size: 12px; color: var(--sk-ink2); }
@media (max-width: 1180px) { .md { grid-template-columns: minmax(0, 1fr); } .det { position: static; } }
@media (max-width: 700px) {
  .who { grid-template-columns: minmax(0, 1fr); }
  .lh { grid-template-columns: minmax(0, 1fr) 96px; } .lh > span:nth-child(2), .lh > span:nth-child(3) { display: none; }
  .lr { grid-template-columns: minmax(0, 1fr) 96px; gap: 2px 10px; padding: 9px 12px; }
  .lr .nm, .lr .sk, .lr .me { grid-column: 1; } .lr .dots { grid-column: 2; grid-row: 1 / span 3; }
  .rg { grid-template-columns: 50px repeat(4, minmax(0, 1fr)); } .rg > div { padding: 6px 5px; font-size: 11px; }
  .rg .v { font-size: 11px; } .rg .s { font-size: 9.5px; } .rg > div.f { font-size: 8.5px; padding: 6px 1px 6px 5px; }
}
</style>
