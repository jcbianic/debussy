<script setup lang="ts">
import { cardLink, type HCard } from "~/utils/home";
import { goOffer } from "~/utils/homeGo";

// L'action du héros : un Go annulable 5 s sur le cadrage mis en avant, jamais sur les lignes de la file. Le nombre de questions ouvertes vient du détail de la carte :
// tant qu'il est inconnu, pas de Go ; des questions ouvertes, on répond d'abord ; sans détail lisible ou sans droit de verdict, on ouvre la fiche.
const props = defineProps<{ item: HCard }>();
const { gw } = useConsole();
const { pending, left, go, cancel } = useDeferredGo();
const task = computed(() => props.item.task);
const detail = useCardDetail(task);
const questions = computed<"loading" | "error" | number>(() => {
  const s = detail.status.value;
  if (s === "error") return "error";
  return s === "mock" || (s === "ready" && !detail.refreshing.value) ? detail.openQuestions.value.length : "loading";
});
const offer = computed(() => goOffer(questions.value, gw.can("verdict"), left.value));
const qsText = computed(() => {
  const q = questions.value;
  if (q === "loading") return "Questions : vérification…";
  if (q === "error") return "Questions : indisponibles";
  return q === 0 ? "Aucune question ouverte" : `${q} ${q > 1 ? "questions ouvertes" : "question ouverte"}`;
});
const hint = computed(() => {
  const o = offer.value;
  if (o.kind === "open") return o.reason === "error" ? "Le détail de la carte est indisponible : ouvre la fiche." : "Ce cœur n'offre pas le verdict à la console : ouvre la fiche.";
  return o.kind === "go" ? "Annulable pendant 5 s" : "";
});

// Le Go reste sur le même bouton pendant le compte à rebours (aria-disabled, pas disabled) : le focus clavier ne se perd pas.
const goBtn = ref<{ $el: HTMLElement } | null>(null);
async function undo() {
  cancel();
  await nextTick();
  goBtn.value?.$el.focus();
}
// Annoncé une fois à l'armement, jamais chaque seconde ; l'annulation et l'envoi sont annoncés par leur toast.
const say = ref("");
watch(() => pending.value?.task, (t) => { say.value = t ? `Go armé sur ${t} : envoi dans 5 secondes. Le bouton Annuler l'interrompt.` : ""; });
</script>

<template>
  <div class="go">
    <span class="qs" :class="{ open: typeof questions === 'number' && questions > 0 }">{{ qsText }}</span>
    <div class="btns" :class="{ pend: offer.kind === 'pending' }">
      <UButton v-if="offer.kind === 'go' || offer.kind === 'pending'" ref="goBtn" size="lg" icon="i-lucide-check" class="gob" :aria-disabled="offer.kind === 'pending' || undefined" :aria-label="offer.kind === 'pending' ? undefined : `Go sur ${item.task}, annulable pendant 5 secondes`" :label="offer.kind === 'pending' ? (offer.left > 0 ? `Go ${pending?.task !== item.task ? `sur ${pending?.task} ` : ''}dans ${offer.left} s` : 'Envoi…') : 'Go'" @click="offer.kind === 'go' && go(item.task, item.framing?.version)" />
      <UButton v-else-if="offer.kind === 'answer-first'" label="Répondre d'abord" icon="i-lucide-reply" size="lg" :to="cardLink(item.task, 'questions')" :aria-label="`Répondre d'abord aux questions de ${item.task}`" />
      <UButton v-else-if="offer.kind === 'open'" label="Ouvrir" icon="i-lucide-arrow-up-right" size="lg" :to="cardLink(item.task, 'cadrage')" :aria-label="`Ouvrir ${item.task}`" />
      <UButton v-else label="Vérification…" size="lg" loading disabled />
      <UButton v-if="offer.kind === 'pending' && offer.left > 0" label="Annuler" icon="i-lucide-undo-2" size="lg" color="neutral" variant="outline" :aria-label="`Annuler le Go sur ${pending?.task}`" @click="undo" />
    </div>
    <p v-if="hint" class="hint" :class="{ ok: offer.kind === 'go' }">{{ hint }}</p>
    <span class="sr-only" role="status" aria-live="polite">{{ say }}</span>
  </div>
</template>

<style scoped>
.go { display: flex; flex-direction: column; align-items: flex-end; gap: 8px; min-width: 0; }
.btns { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
.btns.pend { flex-direction: column; align-items: stretch; }
.btns.pend > * { justify-content: center; }
.qs { display: inline-block; padding: 0 9px; border: 1px solid var(--sk-line2); border-radius: 99px; font-size: 12px; line-height: 20px; color: var(--sk-ink2); white-space: nowrap; }
.qs.open { border-color: var(--sk-human); color: color-mix(in oklab, var(--sk-human) 80%, var(--sk-ink)); font-weight: 700; }
.hint { margin: 0; max-width: 26ch; font-size: 12px; text-align: right; color: var(--sk-ink2); }
.hint.ok { white-space: nowrap; }
.gob[aria-disabled="true"] { opacity: .75; cursor: default; }
@media (max-width: 640px) { .go { align-items: stretch; } .qs { align-self: flex-start; } .btns { justify-content: stretch; } .btns > * { flex: 1 1 auto; justify-content: center; } .hint { max-width: none; text-align: left; } }
</style>
