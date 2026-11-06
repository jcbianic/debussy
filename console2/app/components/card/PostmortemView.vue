<script setup lang="ts">
// Le présentateur de l'onglet Post-mortem : un `vm` (utils/postmortemView) en entrée, le brouillon du formulaire en modèle, des gestes en sortie (enregistrer, modifier, annuler).
// Il garde seulement l'édition des listes du brouillon (ajouter, retirer un élément) ; la lecture au cœur, l'envoi et le toast sont dans composables/usePostmortemOrchestrator.
import { LIMITS, OUTCOMES, type PostmortemDraft } from "~/utils/postmortem";
import { PM_OUTCOME_LABEL, PM_OUTCOME_VIEW, type PostmortemVM } from "~/utils/postmortemView";

const props = defineProps<{ vm: PostmortemVM }>();
const emit = defineEmits<{ submit: []; edit: []; cancel: [] }>();
const draft = defineModel<PostmortemDraft>("draft", { required: true });
const core = computed(() => props.vm.core);
const pm = computed(() => props.vm.pm);

const addItem = (key: "wentWell" | "toImprove") => { if (draft.value[key].length < LIMITS.items) draft.value[key].push(""); };
const addFollowup = () => { if (draft.value.followups.length < LIMITS.followups) draft.value.followups.push({ title: "", kind: "carte" }); };
</script>

<template>
  <section class="pm" aria-label="Post-mortem">
    <template v-if="core">
      <div class="nums det">
        <div v-if="core.expected" class="exp"><h3>Effet attendu au cadrage</h3><p>{{ core.expected }}</p></div>
        <div v-if="core.deliveryMin !== undefined" class="delay">
          <h3>Délai de livraison</h3>
          <span class="num"><b>{{ fmtDuration(core.deliveryMin) }}</b><template v-if="core.targetMin !== undefined"> · cible {{ fmtDuration(core.targetMin) }}<span v-if="vm.coreBar?.late" class="over"> (dépassée)</span></template></span>
          <span v-if="core.targetMin !== undefined" class="track" role="img" :aria-label="`Délai ${fmtDuration(core.deliveryMin)} pour une cible de ${fmtDuration(core.targetMin)}`"><span class="fill" :data-late="vm.coreBar?.late || undefined" :style="{ width: (vm.coreBar?.fill ?? 0) + '%' }" /><span class="mark" :style="{ left: (vm.coreBar?.mark ?? 0) + '%' }" /></span>
        </div>
        <div v-if="core.costUsd !== undefined"><h3>Coût</h3><span class="num"><b>{{ fmtCost(core.costUsd) }}</b></span></div>
      </div>

      <p v-if="vm.readOnlyNote" class="lead">{{ L.card.postmortem.readOnly }}</p>
      <form v-if="vm.showForm" class="form" aria-label="Écrire le post-mortem" @submit.prevent="emit('submit')">
        <p v-if="core.status === 'à écrire'" class="lead">Pas encore de post-mortem pour cette carte livrée. Il est écrit par un humain, après la livraison : ce que le cœur ne peut pas mesurer, c'est si l'effet attendu est vraiment là.</p>
        <p v-else class="lead">Tu modifies le post-mortem écrit : le dernier enregistrement fait foi.</p>
        <fieldset class="seg">
          <legend>L'effet attendu est…</legend>
          <div role="radiogroup" aria-label="Issue" class="segs">
            <button v-for="o in OUTCOMES" :key="o" type="button" role="radio" :aria-checked="draft.outcome === o" :data-on="draft.outcome === o || undefined" :data-tone="o" @click="draft.outcome = o">{{ PM_OUTCOME_LABEL[o] }}</button>
          </div>
        </fieldset>
        <label class="f"><span>Ce qu'on constate <em>obligatoire</em></span>
          <UTextarea v-model="draft.observed" :rows="4" :maxlength="LIMITS.text" placeholder="Qu'observe-t-on depuis la livraison, par rapport à l'effet attendu ?" class="w-full" />
        </label>
        <div class="lists2">
          <div v-for="(key, k) in (['wentWell', 'toImprove'] as const)" :key="key" class="f">
            <span>{{ k === 0 ? "Ce qui a bien marché" : "À améliorer" }}</span>
            <div v-for="(_, i) in draft[key]" :key="i" class="row">
              <UInput v-model="draft[key][i]" :maxlength="LIMITS.text" :aria-label="`${k === 0 ? 'Ce qui a bien marché' : 'À améliorer'} ${i + 1}`" class="grow" />
              <UButton icon="i-lucide-x" color="neutral" variant="ghost" size="sm" :aria-label="`Retirer l'élément ${i + 1}`" @click="draft[key].splice(i, 1)" />
            </div>
            <UButton v-if="draft[key].length < LIMITS.items" type="button" icon="i-lucide-plus" label="Ajouter" color="neutral" variant="ghost" size="sm" class="self-start" @click="addItem(key)" />
          </div>
        </div>
        <div class="f">
          <span>Suites</span>
          <p v-if="core.status === 'écrit'" class="hint">Une suite reprise telle quelle (même type, même titre) reste reliée à sa carte ; une suite nouvelle de type « carte » ouvre une nouvelle carte.</p>
          <div v-for="(f, i) in draft.followups" :key="i" class="row">
            <UInput v-model="f.title" :maxlength="LIMITS.text" placeholder="Titre de la suite" :aria-label="`Titre de la suite ${i + 1}`" class="grow" />
            <select v-model="f.kind" class="kind-sel" :aria-label="`Type de la suite ${i + 1}`"><option value="carte">Carte</option><option value="issue">Issue</option></select>
            <UButton icon="i-lucide-x" color="neutral" variant="ghost" size="sm" :aria-label="`Retirer la suite ${i + 1}`" @click="draft.followups.splice(i, 1)" />
          </div>
          <UButton v-if="draft.followups.length < LIMITS.followups" type="button" icon="i-lucide-plus" label="Ajouter une suite" color="neutral" variant="ghost" size="sm" class="self-start" @click="addFollowup" />
        </div>
        <p class="hint"><UIcon name="i-lucide-graduation-cap" class="size-4" /> Un résultat partiel ou manqué devient une leçon pour les prochains cadrages.</p>
        <p v-if="vm.problem" class="problem" role="alert">{{ vm.problem }}</p>
        <div class="actions">
          <UButton type="submit" :loading="vm.sending" :disabled="vm.sending" icon="i-lucide-clipboard-check" label="Enregistrer le post-mortem" />
          <UButton v-if="vm.editing" type="button" color="neutral" variant="ghost" label="Annuler" @click="emit('cancel')" />
        </div>
      </form>

      <template v-else>
        <p v-if="core.outcome" class="outcome" :data-tone="PM_OUTCOME_VIEW[core.outcome].tone"><UIcon :name="PM_OUTCOME_VIEW[core.outcome].icon" class="size-5" /><b>{{ PM_OUTCOME_VIEW[core.outcome].text }}</b><span class="prop">Écrit{{ vm.recorded ? ` ${vm.recorded}` : "" }}.</span>
          <UButton icon="i-lucide-pencil" label="Modifier" color="neutral" variant="outline" size="sm" class="mod" :disabled="!vm.canEdit" @click="emit('edit')" /></p>
        <div class="cmp"><div><h3>Constaté</h3><p>{{ core.observed }}</p></div></div>
        <div class="lists">
          <div v-if="core.wentWell.length"><h3>Ce qui a bien marché</h3><ul><li v-for="(w, i) in core.wentWell" :key="i"><UIcon name="i-lucide-check" class="size-4 i ok" />{{ w }}</li></ul></div>
          <div v-if="core.toImprove.length"><h3>À améliorer</h3><ul><li v-for="(w, i) in core.toImprove" :key="i"><UIcon name="i-lucide-arrow-up-right" class="size-4 i" />{{ w }}</li></ul></div>
        </div>
        <div v-if="core.followups.length" class="fu">
          <h3>Suites</h3>
          <ul>
            <li v-for="(f, i) in core.followups" :key="i">
              <NuxtLink v-if="f.kind === 'carte' && f.task" :to="`/board/tasks/${f.task}`"><span class="mono">{{ f.task }}</span> {{ f.title }}<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
              <span v-else>{{ f.title }} <span class="kind">{{ f.kind }}</span></span>
            </li>
          </ul>
        </div>
        <p v-if="core.outcome && core.outcome !== 'atteint'" class="hint"><UIcon name="i-lucide-graduation-cap" class="size-4" /> Un résultat partiel ou manqué devient une leçon pour les prochains cadrages.</p>
      </template>
    </template>
    <template v-else-if="pm">
      <p class="outcome" :data-tone="PM_OUTCOME_VIEW[pm.outcome].tone"><UIcon :name="PM_OUTCOME_VIEW[pm.outcome].icon" class="size-5" /><b>{{ PM_OUTCOME_VIEW[pm.outcome].text }}</b><span class="prop">Proposition de bilan, à valider.</span></p>
      <div class="cmp">
        <div><h3>Attendu</h3><p>{{ pm.expected }}</p></div>
        <div><h3>Constaté</h3><p>{{ pm.observed }}</p></div>
      </div>
      <div class="nums">
        <div class="delay">
          <span class="num"><b>{{ pm.deliveryMin }} min</b> · cible {{ pm.targetMin }} min<span v-if="vm.proposalBar?.late" class="over"> (dépassée)</span></span>
          <span class="track" role="img" :aria-label="`Délai ${pm.deliveryMin} minutes pour une cible de ${pm.targetMin}`"><span class="fill" :data-late="vm.proposalBar?.late || undefined" :style="{ width: (vm.proposalBar?.fill ?? 0) + '%' }" /><span class="mark" :style="{ left: (vm.proposalBar?.mark ?? 0) + '%' }" /></span>
        </div>
        <span class="num">Coût <b>{{ fmtCost(pm.cost) }}</b></span>
      </div>
      <div class="lists">
        <div v-if="pm.wentWell.length"><h3>Ce qui a bien marché</h3><ul><li v-for="w in pm.wentWell" :key="w"><UIcon name="i-lucide-check" class="size-4 i ok" />{{ w }}</li></ul></div>
        <div v-if="pm.toImprove.length"><h3>À améliorer</h3><ul><li v-for="w in pm.toImprove" :key="w"><UIcon name="i-lucide-arrow-up-right" class="size-4 i" />{{ w }}</li></ul></div>
      </div>
      <div v-if="pm.followups.length" class="fu">
        <h3>Suites</h3>
        <ul>
          <li v-for="f in pm.followups" :key="f.id">
            <NuxtLink v-if="f.kind === 'carte'" :to="`/board/tasks/${f.id}`"><span class="mono">{{ f.id }}</span> {{ f.title }}<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
            <span v-else><span class="mono">{{ f.id }}</span> {{ f.title }} <span class="kind">issue</span></span>
          </li>
        </ul>
      </div>
    </template>
    <div v-else class="empty">
      <UIcon name="i-lucide-clipboard-check" class="size-6" />
      <p><b>Pas encore de post-mortem</b></p>
      <p>À la livraison, une session rédigera un bilan : effet attendu contre effet constaté, délai contre cible, coût, ce qui a bien marché, ce qui est à améliorer, et les suites à ouvrir.</p>
    </div>
  </section>
</template>

<style scoped>
.nums.det { padding-bottom: 14px; border-bottom: 1px solid var(--sk-line); align-items: flex-start; }
.exp { max-width: 62ch; } .exp p { margin: 0; font-size: 14.5px; line-height: 1.55; }
.form { display: flex; flex-direction: column; gap: 20px; max-width: 760px; }
.lead { margin: 0; font-size: 14px; color: var(--sk-ink2); max-width: 65ch; line-height: 1.5; }
.seg { border: 0; margin: 0; padding: 0; } .seg legend { padding: 0; margin-bottom: 8px; font-size: 13px; font-weight: 600; color: var(--sk-ink2); }
.segs { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); overflow: hidden; }
.segs button { min-height: 38px; padding: 0 20px; border: 0; border-right: 1px solid var(--sk-line2); background: var(--sk-surface); color: var(--sk-ink); font: 500 14px var(--sk-font-ui); cursor: pointer; } .segs button:last-child { border-right: 0; }
.segs button:hover { background: var(--sk-sunk); } .segs button:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.segs button[data-on] { color: var(--sk-ground); font-weight: 600; } .segs button[data-on][data-tone="atteint"] { background: var(--sk-ok); } .segs button[data-on][data-tone="partiel"] { background: var(--sk-warn); } .segs button[data-on][data-tone="manqué"] { background: var(--sk-bad); }
.f { display: flex; flex-direction: column; gap: 8px; } .f > span { font-size: 13px; font-weight: 600; color: var(--sk-ink2); } .f em { font-weight: 400; font-style: normal; color: var(--sk-ink3); margin-left: 6px; font-size: 12px; }
.lists2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; }
.row { display: flex; gap: 6px; align-items: center; } .grow { flex: 1; min-width: 0; }
.kind-sel { height: 32px; padding: 0 8px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-surface); color: var(--sk-ink); font: 13.5px var(--sk-font-ui); }
.hint { display: flex; gap: 8px; align-items: center; margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.problem { margin: 0; padding: 8px 12px; border: 1px solid var(--sk-bad); border-radius: var(--sk-radius); color: var(--sk-bad); font-size: 13.5px; }
.actions { display: flex; gap: 8px; } .mod { margin-left: auto; }
.pm { display: flex; flex-direction: column; gap: 22px; max-width: 900px; }
.outcome { margin: 0; display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; font-size: 18px; }
.outcome[data-tone="ok"] { color: var(--sk-ok); } .outcome[data-tone="warn"] { color: var(--sk-warn); } .outcome[data-tone="bad"] { color: var(--sk-bad); }
.prop { font-size: 12.5px; color: var(--sk-ink3); }
h3 { margin: 0 0 6px; font-size: 13px; font-weight: 600; color: var(--sk-ink2); }
.cmp { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 28px; padding-top: 14px; border-top: 1px solid var(--sk-line); }
.cmp p { margin: 0; max-width: 65ch; font-size: 14.5px; line-height: 1.55; text-wrap: pretty; }
.nums { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px 36px; font-size: 14px; }
.delay { display: flex; flex-direction: column; gap: 6px; min-width: 260px; }
.over { color: var(--sk-warn); }
.track { position: relative; height: 6px; border-radius: 3px; background: var(--sk-sunk); border: 1px solid var(--sk-line2); }
.fill { position: absolute; inset: 0 auto 0 0; background: var(--sk-ok); border-radius: 3px; } .fill[data-late] { background: var(--sk-warn); }
.mark { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--sk-ink); }
.lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 28px; padding-top: 14px; border-top: 1px solid var(--sk-line); }
ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
li { display: flex; gap: 8px; font-size: 14px; line-height: 1.45; max-width: 65ch; } .i { flex: none; margin-top: 2px; color: var(--sk-ink3); } .i.ok { color: var(--sk-ok); }
.fu { padding-top: 14px; border-top: 1px solid var(--sk-line); }
.fu a { display: inline-flex; align-items: center; gap: 6px; color: var(--sk-accent); font-weight: 500; text-decoration: underline; text-underline-offset: 3px; }
.kind { font-size: 11.5px; color: var(--sk-ink3); border: 1px solid var(--sk-line2); border-radius: 99px; padding: 0 7px; }
.empty { display: flex; flex-direction: column; gap: 6px; padding: 24px 0; color: var(--sk-ink3); max-width: 60ch; } .empty p { margin: 0; font-size: 13.5px; } .empty b { color: var(--sk-ink2); }
</style>
