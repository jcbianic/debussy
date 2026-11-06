<script setup lang="ts">
import { useCardReview } from "~/composables/card-detail/slices";
import type { CardDetail, DiffFile } from "~/data/types";

const props = defineProps<{ detail: CardDetail }>();
const { comments, draftCount, addComment, removeComment, sendComments, mode, isSending } = useCardReview(props.detail.task);
const toast = useToast();
// Lecture seule tant que le cœur ne sait pas recevoir de commentaires : pas de « + », pas de barre « Renvoyer », pas de brouillons.
// Une carte livrée aussi (son post-mortem existe) : un retour sur son diff ouvre un correctif, pas une reprise (le cœur le refuse).
const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
const delivered = computed(() => !!props.detail.core?.postmortem);
const readonly = computed(() => !gateway.has("card-comments") || delivered.value);
const diff = computed(() => props.detail.diff);
const files = computed(() => diff.value?.files ?? []);
const idx = ref(0);
watch(files, () => { if (idx.value >= files.value.length) idx.value = 0; });
const cur = computed<DiffFile | undefined>(() => files.value[idx.value]);
const total = computed(() => files.value.reduce((a, f) => ({ add: a.add + f.add, del: a.del + f.del }), { add: 0, del: 0 }));
const st = { modified: { l: "modifié", i: "i-lucide-file-pen" }, renamed: { l: "renommé", i: "i-lucide-file-symlink" }, added: { l: "ajouté", i: "i-lucide-file-plus" }, deleted: { l: "supprimé", i: "i-lucide-file-minus" } } as const;

// Numérotation : l'ancien côté compte ctx+del, le nouveau ctx+add ; on affiche la ligne du nouveau côté (ou de l'ancien pour une suppression).
const rows = computed(() => {
  if (!cur.value) return [];
  const out: { kind: "hunk" | "line"; t: string; n?: number; text: string; h: number; l: number }[] = [];
  for (const [hi, h] of cur.value.hunks.entries()) {
    out.push({ kind: "hunk", t: "hunk", text: h.header, h: hi, l: -1 });
    const m = /@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(h.header);
    let o = m ? +m[1]! : 1, n = m ? +m[2]! : 1;
    for (const [li, l] of h.lines.entries()) {
      if (l.t === "del") out.push({ kind: "line", t: "del", n: o++, text: l.text, h: hi, l: li });
      else if (l.t === "add") out.push({ kind: "line", t: "add", n: n++, text: l.text, h: hi, l: li });
      else { out.push({ kind: "line", t: "ctx", n: n, text: l.text, h: hi, l: li }); o++; n++; }
    }
  }
  return out;
});

function move(d: number, e: KeyboardEvent) {
  if (!files.value.length) return;
  e.preventDefault();
  idx.value = (idx.value + d + files.value.length) % files.value.length;
  nextTick(() => document.querySelector<HTMLElement>(`[data-diff-file="${idx.value}"]`)?.focus());
}
const forLine = (h: number, l: number) => comments.value.filter((c) => c.file === cur.value?.path && c.hunk === h && c.line === l);
const countFor = (path: string) => comments.value.filter((c) => c.file === path).length;
const composer = ref<{ h: number; l: number } | null>(null);
const text = ref("");
function openComposer(h: number, l: number) { composer.value = { h, l }; text.value = ""; nextTick(() => document.querySelector<HTMLTextAreaElement>(".composer textarea")?.focus()); }
function submit() {
  if (!composer.value || !text.value.trim() || !cur.value) return;
  addComment(cur.value.path, composer.value.h, composer.value.l, text.value);
  composer.value = null; text.value = "";
}
const sending = computed(() => isSending("comments"));
const err = ref("");
async function sendAll() {
  const n = draftCount.value;
  if (sending.value) return;
  err.value = "";
  const r = await sendComments();
  if (!r.ok) { err.value = r.message; toast.add({ title: "Retours non envoyés", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: `${n} retour${n > 1 ? "s" : ""} ${mode.value.feedbackToSession ? "renvoyé" + (n > 1 ? "s" : "") + " à la session" : "envoyé" + (n > 1 ? "s" : "")}`, description: mode.value.feedbackToSession ? diff.value?.source : "La session de la carte reprend avec ces retours, puis la carte repasse « À valider »", color: "success", icon: "i-lucide-send" });
}
// Statut d'un retour : brouillon local, envoyé à la session de la carte, ou pris en compte par une session finie après lui.
const statusOf = (c: { status: string; consumedIteration?: number }) => (c.status === "draft" ? "brouillon" : c.status === "considered" ? (c.consumedIteration === undefined ? "pris en compte" : `pris en compte à l'itération ${c.consumedIteration}`) : mode.value.feedbackToSession ? "envoyé" : "envoyé à la session");
watch(idx, () => { composer.value = null; });
const dir = (p: string) => p.includes("/") ? p.slice(0, p.lastIndexOf("/") + 1) : "";
const base = (p: string) => p.slice(p.lastIndexOf("/") + 1);
</script>

<template>
  <div class="pane">
    <div v-if="diff && files.length" class="diff">
      <header class="head">
        <div class="l1">
          <span class="lbl">{{ diff.label }}</span>
          <span v-if="diff.proposed" class="prop"><UIcon name="i-lucide-hourglass" class="ic" />proposé, pas encore appliqué</span>
        </div>
        <div class="l2">
          <span>Source : <span class="mono">{{ diff.source }}</span></span>
          <span class="num">{{ files.length }} fichier{{ files.length > 1 ? "s" : "" }} · <b class="a">+{{ total.add }}</b> <b class="d">−{{ total.del }}</b></span>
        </div>
      </header>

      <p v-if="diff.truncated" class="trunc" role="note"><UIcon name="i-lucide-scissors" class="ic" />Diff tronqué : le cœur borne le diff à 200 Ko, 60 fichiers et 2 000 lignes par fichier. Le reste est dans le dépôt.</p>

      <div v-if="!readonly" class="bar" :data-on="draftCount > 0">
        <UIcon name="i-lucide-messages-square" class="ic" />
        <span class="num"><b>{{ draftCount }}</b> {{ draftCount > 1 ? "retours en brouillon" : "retour en brouillon" }}</span>
        <UButton label="Renvoyer à la session" icon="i-lucide-send" size="sm" :loading="sending" :disabled="draftCount === 0 || sending" @click="sendAll" />
        <span v-if="sending" class="hint2" role="status">envoi…</span>
        <span v-else-if="!mode.feedbackToSession" class="hint2">Bloquants : la session de la carte reprend avec eux, puis la carte repasse « À valider ».</span>
      </div>
      <p v-if="err" class="trunc bad" role="alert"><UIcon name="i-lucide-circle-alert" class="ic" />{{ err }}</p>

      <div class="body">
        <ul class="files" role="listbox" aria-label="Fichiers modifiés" aria-orientation="vertical">
          <li v-for="(f, i) in files" :key="f.path" role="presentation">
            <button
              type="button" role="option" :aria-selected="i === idx" :tabindex="i === idx ? 0 : -1" :data-diff-file="i"
              :class="{ on: i === idx }" @click="idx = i"
              @keydown.down="move(1, $event)" @keydown.up="move(-1, $event)"
            >
              <UIcon :name="st[f.status].i" class="ic" :data-s="f.status" />
              <span class="path"><span class="dir mono">{{ dir(f.path) }}</span><span class="bn mono">{{ base(f.path) }}</span></span>
              <span class="stat num"><span class="sl">{{ st[f.status].l }}</span><span v-if="countFor(f.path)" class="cc num" :title="`${countFor(f.path)} commentaire(s)`"><UIcon name="i-lucide-message-square" class="ic2" />{{ countFor(f.path) }}</span><b class="a">+{{ f.add }}</b><b class="d">−{{ f.del }}</b></span>
            </button>
          </li>
        </ul>

        <section v-if="cur" class="view" :aria-label="`Diff de ${cur.path}`">
          <div class="vh mono">{{ cur.path }}</div>
          <div class="scroll" tabindex="0">
            <table class="code">
              <tbody>
                <template v-for="(r, i) in rows" :key="i">
                  <tr v-if="r.kind === 'hunk'" class="hunk"><td class="n" /><td class="g" /><td class="tx">{{ r.text }}</td></tr>
                  <tr v-else :class="r.t">
                    <td class="n"><button v-if="!readonly" type="button" class="plus" :aria-label="`Commenter la ligne ${r.n}`" @click="openComposer(r.h, r.l)"><UIcon name="i-lucide-plus" /></button><span class="nn">{{ r.n }}</span></td>
                    <td class="g">{{ r.t === "add" ? "+" : r.t === "del" ? "−" : "" }}</td><td class="tx">{{ r.text || " " }}</td>
                  </tr>
                  <tr v-for="c in forLine(r.h, r.l)" :key="c.id" class="cm"><td colspan="3">
                    <div class="cmb" :data-s="c.status"><UIcon name="i-lucide-message-square" class="ic" />
                      <span class="ct">{{ c.text }}</span><span class="cs">{{ statusOf(c) }}</span>
                      <UButton v-if="c.status === 'draft'" icon="i-lucide-trash-2" size="xs" color="neutral" variant="ghost" aria-label="Supprimer le brouillon" @click="removeComment(c.id)" />
                    </div></td></tr>
                  <tr v-if="composer && composer.h === r.h && composer.l === r.l" class="cm composer"><td colspan="3">
                    <form class="cmb edit" @submit.prevent="submit">
                      <UTextarea v-model="text" :rows="2" autoresize placeholder="Ton retour sur cette ligne… (Entrée envoie, Échap annule)" class="grow" @keydown.enter.exact.prevent="submit" @keydown.esc.prevent="composer = null" />
                      <UButton type="submit" label="Commenter" size="sm" :disabled="!text.trim()" /><UButton label="Annuler" size="sm" color="neutral" variant="ghost" @click="composer = null" />
                    </form></td></tr>
                </template>
              </tbody>
            </table>
          </div>
        </section>
      </div>
      <p class="legend"><UKbd value="arrowup" /> <UKbd value="arrowdown" /> change de fichier<template v-if="readonly && delivered"> · carte livrée : un retour sur ce diff ouvre un correctif (dépose une idée)</template><template v-else-if="readonly"> · lecture seule : les commentaires sur le diff arrivent quand le cœur saura les recevoir</template><template v-else> · survole une ligne pour la commenter<template v-if="mode.simulated"> · diff simulé</template></template></p>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-git-compare" class="big" />
      <p class="t">Pas encore de diff.</p>
      <p class="s">Le diff arrive avec les premiers commits de la branche de la carte : il montre ce que la session a réellement changé, fichier par fichier, avant l'atterrissage.</p>
    </div>
  </div>
</template>

<style scoped>
.diff { display: flex; flex-direction: column; gap: 14px; }
.head { display: flex; flex-direction: column; gap: 4px; }
.l1 { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px; }
.lbl { font-size: 15px; font-weight: 600; }
.prop { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--sk-warn); }
.l2 { display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 12.5px; color: var(--sk-ink3); }
.a { color: var(--sk-ok); font-weight: 600; } .d { color: var(--sk-bad); font-weight: 600; }
.ic { width: 14px; height: 14px; flex: none; }
.body { display: grid; grid-template-columns: minmax(220px, 300px) minmax(0, 1fr); gap: 16px; align-items: start; }
@media (max-width: 860px) { .body { grid-template-columns: minmax(0, 1fr); } }
.files { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; border-top: 1px solid var(--sk-line); }
.files button { width: 100%; display: grid; grid-template-columns: 16px minmax(0, 1fr); gap: 2px 8px; text-align: left; padding: 8px 8px; background: none; border: 0; border-bottom: 1px solid var(--sk-line); color: var(--sk-ink); cursor: pointer; font-size: 12.5px; border-radius: 0; }
.files button:hover { background: var(--sk-sunk); }
.files button.on { background: color-mix(in oklab, var(--sk-accent) 12%, transparent); }
.files button:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.files .ic[data-s="added"] { color: var(--sk-ok); } .files .ic[data-s="deleted"] { color: var(--sk-bad); } .files .ic[data-s="modified"] { color: var(--sk-info); }
.path { min-width: 0; overflow-wrap: anywhere; font-size: 12px; line-height: 1.35; }
.dir { color: var(--sk-ink3); } .bn { font-weight: 600; }
.stat { grid-column: 2; display: flex; gap: 8px; font-size: 11.5px; color: var(--sk-ink3); }
.sl { margin-right: auto; }
.view { min-width: 0; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-sunk); overflow: hidden; }
.vh { padding: 7px 12px; font-size: 12px; color: var(--sk-ink2); border-bottom: 1px solid var(--sk-line); background: var(--sk-surface); overflow-wrap: anywhere; }
.scroll { overflow: auto; max-height: 62vh; container-type: inline-size; }
.scroll:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.code { border-collapse: collapse; font: 12.5px/1.55 var(--sk-font-mono); min-width: 100%; }
.code td { padding: 0; vertical-align: top; }
.n { width: 1%; min-width: 44px; padding: 0 10px 0 12px !important; text-align: right; color: var(--sk-ink3); user-select: none; font-variant-numeric: tabular-nums; position: sticky; left: 0; background: var(--sk-sunk); }
.g { width: 1%; padding: 0 6px !important; color: var(--sk-ink3); user-select: none; }
.tx { white-space: pre; padding-right: 16px !important; tab-size: 2; }
tr.add { background: color-mix(in oklab, var(--sk-ok) 15%, transparent); }
tr.del { background: color-mix(in oklab, var(--sk-bad) 15%, transparent); }
tr.add .n { background: color-mix(in oklab, var(--sk-ok) 15%, var(--sk-sunk)); }
tr.del .n { background: color-mix(in oklab, var(--sk-bad) 15%, var(--sk-sunk)); }
tr.add .g { color: var(--sk-ok); } tr.del .g { color: var(--sk-bad); }
tr.hunk td { color: var(--sk-ink3); background: color-mix(in oklab, var(--sk-info) 8%, transparent); padding-top: 3px; padding-bottom: 3px; }
tr.hunk .n { background: color-mix(in oklab, var(--sk-info) 8%, var(--sk-sunk)); }
.bar { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink2); }
.bar .num { margin-right: auto; } .bar[data-on="true"] { border-color: var(--sk-accent); color: var(--sk-ink); }
.cc { display: inline-flex; align-items: center; gap: 3px; color: var(--sk-accent); } .ic2 { width: 12px; height: 12px; }
.plus { position: absolute; left: 2px; top: 1px; width: 18px; height: 18px; display: grid; place-items: center; border: 0; border-radius: 3px; background: var(--sk-accent); color: var(--sk-on-accent); cursor: pointer; opacity: 0; font-size: 12px; }
tr:hover .plus, .plus:focus-visible { opacity: 1; }
.plus:focus-visible { outline: 2px solid var(--sk-ink); outline-offset: 1px; }
tr.cm td { padding: 6px 12px 8px 56px; white-space: normal; background: var(--sk-surface); font-family: var(--sk-font-ui); }
/* Reste dans la partie visible : une ligne de code longue fait défiler le tableau, pas le retour. */
.cmb { display: flex; align-items: flex-start; gap: 8px; font-size: 13px; line-height: 1.45; width: min(640px, calc(100cqw - 70px)); position: sticky; left: 56px; }
.cmb.edit { align-items: flex-end; flex-wrap: wrap; }
.ct { flex: 1; min-width: 0; overflow-wrap: anywhere; } .cs { font-size: 11.5px; color: var(--sk-ink3); }
.cmb[data-s="draft"] .cs { color: var(--sk-warn); } .cmb[data-s="sent"] .cs { color: var(--sk-info, var(--sk-ink2)); } .cmb[data-s="considered"] .cs { color: var(--sk-ok); }
.hint2 { font-size: 12px; color: var(--sk-ink3); } .trunc.bad { border-color: var(--sk-bad); } .trunc.bad .ic { color: var(--sk-bad); }
.grow { flex: 1; min-width: 220px; }
.trunc { margin: 0; display: flex; align-items: center; gap: 8px; padding: 8px 12px; border: 1px solid var(--sk-warn); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink); }
.trunc .ic { color: var(--sk-warn); }
.legend { margin: 0; font-size: 12px; color: var(--sk-ink3); display: flex; align-items: center; gap: 4px; }
.empty { display: flex; flex-direction: column; gap: 8px; padding: 36px 4px; max-width: 56ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; line-height: 1.55; }
</style>
