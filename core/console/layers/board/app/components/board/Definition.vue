<script setup lang="ts">
// The board's definition, to edit: the TOML text of its file, which the gateway checks whole when it is saved. A mistake is refused with
// its place (« states[2].from : … ») and changes nothing: the board stays on its active definition. Why the file does not read, unless
// it is the active definition (then it is the board's own problem, which the page says). Presenter: the page holds the draft (v-model)
// and saves it. Its hint sums up the grammar of core/domain/debussy/board/model.py in French; Definition.test.ts holds it to it.
import type { BoardFile } from "../../utils/boards";

defineProps<{ file: BoardFile; busy: boolean; failure: string; dirty: boolean }>();
const draft = defineModel<string>({ required: true });
defineEmits<{ save: []; reset: [] }>();
</script>

<template>
  <section class="board-definition" data-test="board-definition">
    <p class="board-definition__file"><code>{{ file.path }}</code> — {{ boardFileText(file) }}</p>
    <BaseNotice v-if="file.problem && file.status !== 'same'" tone="bad" icon="i-lucide-file-warning" data-test="board-file-problem">{{ file.problem }}</BaseNotice>
    <form class="form-stack form-stack--start" @submit.prevent="$emit('save')">
      <UTextarea v-model="draft" class="field-wide board-editor" :rows="24" spellcheck="false" aria-label="Définition du board (TOML)" data-test="board-editor" />
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-save-error">{{ failure }}</BaseNotice>
      <div class="board-definition__actions">
        <UButton type="submit" label="Enregistrer" icon="i-lucide-save" :loading="busy" :disabled="!dirty" data-test="board-save" />
        <UButton color="neutral" variant="ghost" label="Revenir au fichier" :disabled="!dirty" @click="$emit('reset')" />
      </div>
    </form>
    <details class="board-grammar">
      <summary>La grammaire d'un board</summary>
      <pre>[board]                       name (requis), description, repository = "owner/name"   (sans : le Product)
                              icon = "…", color = "…"   (son allure, parmi celles que Debussy connaît)
                              master = "…"   (le rôle de son master ; sans : board-master, celui du core)
[[states]]                    id (un mot), label, start = true, from = ["…"]   (sans from : de partout)
                              when = { artifact = "…" } ou { decision = "…" }   (une liste : toutes)
                              end = "success" ou "failure"   (un état de fin : une carte y a fini, et comment)
                              fold = true   (ses cartes s'affichent repliées sur une ligne par défaut)
[[columns]]                   id, label, states = ["…"]   (sans : une colonne par état)
[[types]]                     id, label, states = ["…"]   (les types de carte et leur chemin ; sans type : aucune carte)
                              from = { état = ["…"] }   (remplace celui du board, pour ses cartes)
                              orchestrator = "…"   (le rôle de l'agent donné à chacune de ses cartes ; card-orchestrator : celui du core)
[[types.artifacts]]           id, label, group, form = "questionnaire"   (les types d'artefact de ses cartes, rangés par catégorie)
[[types.decisions]]           id, label, on = ["…"], by = "director", options = [{ id, label, green, note }]
[[types.journal]]             id, label, by = "director" ou "session", answers = "…"   (le genre auquel il répond : une ligne de celui-ci attend sa réponse)
[[lanes.states]]              id, label, start = true, from = ["…"], end = "success" ou "failure"   (les états des lanes du board, comme [[states]] ;
                              pas de fold : la console replie des cartes, pas des lanes ; sans lanes, le board n'en ouvre aucune)
                              when = { artifact = "…" } ou { decision = "…" } (d'un type de lane), et ces deux-là, propres à la lane, vraies sans rien à attendre :
                              { cards = "…" } (toutes ses cartes sont à l'un de ces états du board), { lanes = "…" } (toutes les lanes qui y atterrissent le sont à l'un de ces états de lane)
[[lanes.types]]               id, label, branch = "…", wake = ["…"], orchestrator = "…", states = ["…"], from = { état = ["…"] }   (au moins un type si le board déclare des lanes ;
                              une lane a le sien, fixé à son ouverture ; comme un type de carte, avec ses [[lanes.types.artifacts]], [[lanes.types.decisions]] et [[lanes.types.journal]])
                              branch : le préfixe de la branche de ses lanes, un mot (sans : lane) ; wake : les états de carte du board qui réveillent son orchestrateur (sans : tous)
                              orchestrator : le rôle de l'agent donné à chacune de ses lanes (lane-orchestrator : celui du core)
[roles.chef]                  instructions, skills, allowed_tools, disallowed_tools, model, effort   (chef : l'id d'un rôle de ses agents ;
                              il complète, champ à champ, celui de l'instance, roles/chef.toml, et celui du core)
[roles.chef.persona]          name, face, personality   (qui ses agents disent être ; face : une image du dépôt de l'instance)
[activity]                    first = "awaits" ou "failed", late = 60   (qui passe d'abord ; l'attente du Directeur en retard, en minutes)

Une condition ne concerne que les cartes dont le type déclare ce qu'elle lit. Une carte ne
passe que par le chemin de son type ; hors de son chemin, elle peut aller n'importe où sur lui.</pre>
    </details>
  </section>
</template>
