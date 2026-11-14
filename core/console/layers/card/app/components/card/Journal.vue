<script setup lang="ts">
// A journal, as the former engine (`legacy`) drew a card's: by day, the newest first; each line its hour, its icon, who wrote it and what, the state the
// card was at, a decision's note quoted. `wide`: the lines of several cards (a board's, one of its states', the instance's), each names its
// card. Whose lines it shows (`who`) is the caller's, read by the gateway; older lines are asked for (`older`) while `more`.
import type { CardJournalWho, CardLine } from "../../utils/cards";

const props = withDefaults(defineProps<{ lines: readonly CardLine[]; now: number; wide?: boolean; more?: boolean; busy?: boolean; failure?: string; empty?: string }>(), {
  wide: false, more: false, busy: false, failure: "", empty: "Rien n'est écrit.",
});
const who = defineModel<CardJournalWho>("who", { default: "all" });
defineEmits<{ older: [] }>();
const WHO: { id: CardJournalWho; label: string }[] = [{ id: "all", label: "Tout" }, { id: "director", label: "Le Directeur" }];
const days = computed(() => cardJournalDays(props.lines, props.now));
</script>

<template>
  <div class="card-journal" data-test="card-journal">
    <BaseSegmented v-model="who" :options="WHO" label="Lignes montrées" />
    <BaseEmpty v-if="!lines.length">{{ who === "director" ? "Le Directeur n'a rien écrit ici." : empty }}</BaseEmpty>
    <section v-for="d in days" :key="d.day" class="card-journal__day">
      <h3>{{ d.label }}</h3>
      <ol>
        <li v-for="l in d.lines" :key="l.id" class="card-line" :data-kind="l.kind" :data-director="l.actor === 'director' || undefined" :data-green="l.green || undefined">
          <time class="num" :datetime="l.at">{{ cardLineHour(l.at) }}</time>
          <span class="card-line__icon"><UIcon :name="cardLineIcon(l)" /></span>
          <div class="card-line__what">
            <!-- one line: Vue drops a blank that holds a line break between two elements -->
            <p><b>{{ l.actor_name }}</b> <template v-if="l.kind === 'artifact'">a déposé <a :href="cardArtifactUrl(l.card, l.id)" target="_blank" rel="noopener" class="card-link">{{ l.text }}</a> <small>{{ l.label }}</small></template><template v-else>{{ cardLineText(l) }}</template> <BasePill v-if="l.kind === 'decision'" :tone="l.green ? 'ok' : 'bad'" outline>{{ l.green ? "verte" : "renvoyée à l'orchestrateur" }}</BasePill></p>
            <NuxtLink v-if="wide" :to="cardPath({ id: l.card, board: l.board })" class="card-line__card" data-test="card-line-card">n° {{ l.card }} · {{ l.card_title }}</NuxtLink>
            <blockquote v-if="l.note" class="card-line__note">{{ l.note }}</blockquote>
          </div>
          <BasePill v-if="l.state_label" outline class="card-line__state">{{ l.state_label }}</BasePill>
        </li>
      </ol>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div v-if="more" class="card-journal__more">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-history" label="Lignes plus anciennes" :loading="busy" data-test="card-journal-older" @click="$emit('older')" />
    </div>
  </div>
</template>
