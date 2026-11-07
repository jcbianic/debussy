<script setup lang="ts">
// Les entrées d'un contexte de production (MAPPING.md § 28) : un bouton « Entrées (n) » sur son board et la modale qui les liste, groupées par
// leur statut au projet GitHub (« À cadrer », « À reprendre ») ; sans projet (`project` vide, Tempo), toutes les issues ouvertes de ses dépôts
// hors bots, en un seul groupe, sans statut. Aucune n'est une carte avant son Go : la commande `problem` du contrat,
// `description` = la référence de l'entrée, `context` = ce contexte ; le cœur en fait une idée qui suit le flow de self (Cadrage d'abord).
// Lues au cœur à l'ouverture du board (`GET /api/context/<id>/intake`) ; un contexte sans entrées répond 404 : ni bouton ni modale.
import type { ContextIntakeView, IntakeGroupView, IntakeItemView } from "../../contract-guildery/production.ts";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ context: string }>();
const { gw } = useConsole();
const toast = useToast();
const open = ref(false);
const view = ref<ContextIntakeView | null>(null);
const loading = ref(false);
const failure = ref("");
const going = ref<string | null>(null);

async function load(fresh = false) {
  loading.value = true;
  try {
    view.value = await gw.get<ContextIntakeView>(`/api/context/${props.context}/intake`, fresh ? { fresh: 1 } : undefined);
    failure.value = "";
  } catch (error) {
    const status = (error as { statusCode?: number }).statusCode;
    if (status === 404) view.value = null;   // pas d'entrées pour ce contexte : rien à montrer
    else failure.value = (error as { statusMessage?: string }).statusMessage || "le cœur ne répond pas";
  } finally {
    loading.value = false;
  }
}
watch(() => props.context, () => { view.value = null; failure.value = ""; void load(); }, { immediate: true });

const readFailed = computed(() => (view.value && view.value.read.state !== "ok" ? view.value.read : null));
const readText = computed(() => {
  const r = readFailed.value;
  if (!r) return "";
  const why = r.reason ?? "lecture de GitHub en erreur";
  return r.state === "stale" && r.at ? `GitHub ne répond pas (${why}) : entrées lues à ${hhmmLocal(r.at)}` : `Lecture des entrées impossible : ${why}`;
});
const repoName = (repo: string) => repo.split("/").pop() ?? repo;
const pendingOf = (g: IntakeGroupView) => g.items.filter((i) => !i.card).length;
const source = computed(() => (view.value?.project ? `Tes issues du projet ${view.value.project}` : `Les issues ouvertes de ${view.value?.label ?? ""}`));
const where = computed(() => (view.value?.project ? `Projet ${view.value.project}` : "Issues ouvertes"));   // « hors bots » : dans le chapeau (le titre tient à 390 px)

async function go(group: IntakeGroupView, item: IntakeItemView) {
  if (going.value) return;
  going.value = item.ref;
  try {
    const r = await gw.send({ kind: "problem", description: item.ref, context: props.context });
    if (r.ok) {
      const task = (r as { task?: string }).task;
      toast.add({ title: task ? `Carte ${task} créée` : "Carte créée", description: `${repoName(item.repo)}#${item.number} part au cadrage sur le board ${view.value?.label ?? ""}.`, icon: "i-lucide-check", color: "success",
        ...(task ? { actions: [{ label: "Ouvrir", to: `/board/tasks/${task}` }] } : {}) });
      await load(true);
    } else {
      toast.add({ title: `${group.go} refusé`, description: r.error.message, icon: "i-lucide-triangle-alert", color: "error" });
    }
  } finally {
    going.value = null;
  }
}
</script>

<template>
  <template v-if="view">
    <UTooltip :text="`${source} : un Go en fait une carte`">
      <UButton icon="i-lucide-inbox" :label="`Entrées (${view.pending})`" color="neutral" variant="soft" data-testid="intake-open" @click="open = true" />
    </UTooltip>
    <UModal v-model:open="open" :title="`Entrées · ${view.label}`" :description="`${where} · un Go = une carte en Cadrage`" :ui="{ content: 'sm:max-w-2xl' }">
      <template #body>
        <div class="intake">
          <p class="lead">{{ view.project ? `Tes issues ouvertes de ${view.project}, par statut.` : `Les issues ouvertes de ${view.label}, hors bots.` }} Aucune n'est sur le board avant ton Go.</p>
          <UAlert v-if="readText" color="warning" variant="subtle" icon="i-lucide-cloud-off" :description="readText" />
          <UAlert v-if="failure" color="error" variant="subtle" icon="i-lucide-triangle-alert" :description="failure" />
          <section v-for="g in view.groups" :key="g.id" :aria-labelledby="`intake-${g.id}`">
            <h3 :id="`intake-${g.id}`">{{ g.label }} <span class="num">{{ pendingOf(g) }}</span><small v-if="g.statuses.length">{{ g.statuses.join(" · ") }}</small></h3>
            <p v-if="!g.items.length" class="empty">Aucune issue {{ g.statuses.length ? g.statuses.join(" ou ") : "ouverte" }}.</p>
            <ul>
              <li v-for="i in g.items" :key="i.ref" :data-launched="i.card ? '' : undefined">
                <div class="what">
                  <p class="ref"><a v-if="i.url" :href="i.url" target="_blank" rel="noopener">{{ repoName(i.repo) }}#{{ i.number }}</a><span v-else>{{ repoName(i.repo) }}#{{ i.number }}</span><span v-if="i.status" class="st">{{ i.status }}</span></p>
                  <p class="title">{{ i.title }}</p>
                </div>
                <UButton v-if="i.card" :to="`/board/tasks/${i.card}`" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="`Carte ${i.card}`" />
                <UButton v-else size="sm" :icon="g.id === 'resume' ? 'i-lucide-git-pull-request-arrow' : 'i-lucide-play'" :label="g.go" :loading="going === i.ref" :disabled="!!going && going !== i.ref" @click="go(g, i)" />
              </li>
            </ul>
          </section>
        </div>
      </template>
      <template #footer>
        <UButton icon="i-lucide-refresh-cw" label="Relire GitHub" color="neutral" variant="ghost" :loading="loading" @click="load(true)" />
        <UButton label="Fermer" color="neutral" variant="ghost" @click="open = false" />
      </template>
    </UModal>
  </template>
</template>

<style scoped>
.intake { display: flex; flex-direction: column; gap: 18px; }
.lead { margin: 0; color: var(--sk-ink2); font-size: 13px; }
h3 { display: flex; align-items: baseline; gap: 8px; margin: 0 0 8px; font: 600 13px/1.3 var(--sk-font-ui); }
h3 .num { padding: 0 7px; border-radius: 99px; background: var(--sk-sunk); color: var(--sk-ink2); font: 600 11px/18px var(--sk-font-mono); }
h3 small { margin-left: auto; color: var(--sk-ink3); font: 400 11px var(--sk-font-mono); }
ul { display: flex; flex-direction: column; gap: 6px; margin: 0; padding: 0; list-style: none; }
li { display: flex; align-items: center; gap: 12px; padding: 8px 10px; border-radius: var(--sk-radius); background: var(--sk-raised); border: 1px solid var(--sk-line, transparent); }
li[data-launched] { opacity: .7; }
.what { flex: 1; min-width: 0; }
.what p { margin: 0; }
.ref { display: flex; gap: 8px; align-items: center; font: 500 11.5px var(--sk-font-mono); color: var(--sk-ink2); }
.ref a { color: var(--sk-accent); text-decoration: none; }
.st { padding: 0 6px; border-radius: 4px; background: var(--sk-sunk); color: var(--sk-ink3); }
.title { margin-top: 2px !important; font-size: 13.5px; line-height: 1.35; color: var(--sk-ink); overflow-wrap: anywhere; }
.empty { margin: 0; color: var(--sk-ink3); font-size: 13px; }
@media (max-width: 520px) { li { flex-wrap: wrap; gap: 8px; } .what { flex-basis: 100%; } li > :last-child { margin-left: auto; } h3 small { display: none; } }
</style>
