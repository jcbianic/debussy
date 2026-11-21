<script setup lang="ts">
// The board's definition, to edit: the TOML text of its file, which the gateway checks whole when it is saved. A mistake is refused with
// its place (« states[2].from : … ») and changes nothing: the board stays on its active definition. Why the file does not read, unless
// it is the active definition (then it is the board's own problem, which the page says). Presenter: the page holds the draft (v-model)
// and saves it. Its file is shown by its folder: the name of the file is the board's id, which is not read (card 87), the whole path is in the tooltip. Its hint sums up the grammar of core/domain/debussy/board/model.py in French; Definition.test.ts holds it to it.
import type { BoardFile } from "../../utils/boards";

const props = defineProps<{ file: BoardFile; busy: boolean; failure: string; dirty: boolean; cursor?: { line: number; at: number } | null }>();
const draft = defineModel<string>({ required: true });
// A line asked for (`cursor`: the workflow's way to a state's place in the text) is selected in the editor and brought into view.
const root = useTemplateRef<HTMLElement>("root");
watch(() => props.cursor, (c) => {
  const box = root.value?.querySelector("textarea");
  const span = c && boardLineSpan(draft.value, c.line);
  if (!box || !span) return;
  box.focus();
  box.setSelectionRange(span[0], span[1]);
  box.scrollTop = Math.max(0, c.line - 3) * (parseFloat(getComputedStyle(box).lineHeight) || 20);
});
defineEmits<{ save: []; reset: [] }>();
</script>

<template>
  <section ref="root" class="board-definition" data-test="board-definition">
    <p class="board-definition__file"><code :title="file.path">{{ file.path.replace(/[^/]+$/, "") }}</code> — {{ boardFileText(file) }}</p>
    <BaseNotice v-if="file.problem && file.status !== 'same'" tone="bad" icon="i-lucide-file-warning" data-test="board-file-problem">{{ file.problem }}</BaseNotice>
    <form class="form-stack form-stack--start" @submit.prevent="$emit('save')">
      <UTextarea v-model="draft" data-editor data-no-extension class="field-wide board-editor" :rows="24" spellcheck="false" aria-label="Définition du board (TOML)" data-test="board-editor" />
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-save-error">{{ failure }}</BaseNotice>
      <div class="board-definition__actions">
        <UButton type="submit" label="Enregistrer" icon="i-lucide-save" :loading="busy" :disabled="!dirty" data-test="board-save" />
        <UButton color="neutral" variant="ghost" label="Revenir au fichier" :disabled="!dirty" @click="$emit('reset')" />
      </div>
    </form>
    <details class="board-grammar">
      <summary>La grammaire d'un board</summary>
      <pre>[board]                       name (requis), description
                              icon = "…", color = "…"   (son allure, parmi celles que Debussy connaît)
                              self = true   (le board de l'instance, celui qui porte son dépôt ; un seul au plus)
                              steward = "…"   (le poste de Board Steward ; sans : board-steward, celui du core ; false : aucun ; l'ancienne clé master se lit encore une version)
                              recruits = ["…"]   (les agents de l'équipe qui ne tiennent aucun poste ; les titulaires en font partie sans y être listés)
                              model = "poste"   (prend le modèle du core ; le fichier ne dit alors que name, description, icon, color)
[[repositories]]              id (un mot), repository = "owner/name", role, default = true   (un seul par défaut ; sans : le Product)
[[states]]                    id (un mot), label, start = true, from = ["…"]   (sans from : de partout)
                              when = { artifact = "…" } ou { decision = "…" }   (une liste : toutes)
                              end = "success" ou "failure"   (un état de fin : une carte y a fini, et comment)
                              fold = true   (ses cartes s'affichent repliées sur une ligne par défaut)
                              sort = { by = "entered" } ou { activity = ["asks", "awaits", "running", "idle"] }   (l'ordre de ses cartes ; sans : la plus haute d'abord)
                              demandable = ["…"]   (les types d'artefact que le Directeur peut demander pour y entrer)
                              sort = { activity = ["asks", …], by = "newest" ou "entered" }   (l'ordre de ses cartes sur la page du board : les mots d'activité qui passent d'abord, puis le tri dans un groupe)
||||||| 9b9336f77
                              steward = "…"   (le poste de Stage Steward, prévenu de chaque carte qui y entre ; l'ancienne clé master se lit encore une version)
                              steward_after = "7d"   (avec steward : prévenu seulement après ce séjour, 1m à 7d)
[[columns]]                   id, label, states = ["…"]   (sans : une colonne par état)
[[types]]                     id, label, states = ["…"]   (les types de carte et leur chemin ; sans type : aucune carte)
                              from = { état = ["…"] }   (remplace celui du board, pour ses cartes)
                              handler = "…"        (le poste de Handler de ses cartes ; l'ancienne clé orchestrator se lit encore une version ; sa forme longue : { agents = "…", brief = "…", threshold = 60 } : le brief est le travail à faire à ce poste)
[[types.artifacts]]           id, label, group, form = "questionnaire"   (les types d'artefact de ses cartes, rangés par catégorie)
                              description = "…"   (ce qu'il doit contenir, 600 caractères au plus)
                              interactive = "optional"   (never, optional ou always : son dépôt suspend le verdict jusqu'à la réponse)
                              skill = "demo"   (la recette : le skill de l'agent qui sait produire et déposer cet artefact)
                              axes = { device = ["…"] }, default = { device = "…" }   (avec form = "captures" : les axes d'une capture, et la config de référence)
                              optional = true   (facultatif : la carte ne le montre qu'après son premier dépôt ; rien ne peut l'exiger)
[[types.decisions]]           id, label, on = ["…"], by = "director", options = [{ id, label, green, note }]
[[types.journal]]             id, label, by = "director" ou "session", answers = "…"   (le genre auquel il répond : une ligne de celui-ci attend sa réponse)
[activity]                    first = "awaits" ou "failed", late = 60   (qui passe d'abord ; l'attente du Directeur en retard, en minutes)
[watch]                       steward = "…", stalled = "30m" (1m à 7d), silent = "45m" (facultatif), pool = 5 (1 à 20)   (les task stewards : prévenus d'une carte dont le handler
                              s'est arrêté sans un mot, depuis plus de stalled, ou qui travaille sans écrire au journal depuis plus de silent ; chacun garde pool cartes au plus ; steward : le poste de Task Steward)
[targets]                     cost = { m = 8 }, lead = { m = "2d" }, stay = { landing = "15m" }   (des cibles indicatives, rien n'est refusé : le coût en dollars et le délai de livraison
                              (1m à 90d) par type de carte, le séjour dans un état (1m à 7d, jamais un état de fin) par état ; la carte qui les dépasse est signalée au steward du board)
[[routines]]                  id, label, every = "30m" (1m à 7d), type, title, brief   (une carte que le board ouvre de lui-même, à intervalle régulier)
[routines.when]               quota = "ok" ou "warn" (le quota au pire), places = 1   (conditions, toutes requises ; sans : toujours)
[[presets]]                   id, label, capacity   (un réglage nommé du rythme du board, appliqué d'un coup)
[presets.states]              build = 1, …   (la capacité d'un état ; 0 la lève ; les autres états restent comme ils sont)
[presets.paused]              states = ["…"]   (les états en pause ; les autres reprennent)
[[test]]                      id, run, cwd, heavy = true   (les étapes de `debussy test`, dans l'ordre ; run sans shell ; heavy : par la file)

Un poste prend un agent ("ravel"), une liste (["ravel", "satie"] : à parts égales) ou des poids ({ ravel = 2, satie = 1 }),
chaque mission qu'il donne tire son agent au hasard, selon les poids.
Une condition ne concerne que les cartes dont le type déclare ce qu'elle lit. Une carte ne
passe que par le chemin de son type ; hors de son chemin, elle peut aller n'importe où sur lui.</pre>
    </details>
  </section>
</template>
