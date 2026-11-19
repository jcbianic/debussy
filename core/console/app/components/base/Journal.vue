<script setup lang="ts">
// A journal, as the V4 drew a card's: by day, the newest first; each line its hour, its icon, who wrote it and what, the state the
// card was at, a decision's note quoted. The links are the page's (props in, nothing read, nothing navigated here): `lineTo`, the card
// of a line (given, the lines of several cards, a board's, one of its states', the instance's, each name its card); `fileTo`, the file
// a deposit holds. Whose lines it shows (`who`) is the caller's, read by the gateway; older lines are asked for (`older`) while `more`.
import type { JournalLine, JournalWho } from "~/utils/journal";

const props = withDefaults(defineProps<{ lines: readonly JournalLine[]; now: number; lineTo?: (line: JournalLine) => string; fileTo?: (line: JournalLine) => string; more?: boolean; busy?: boolean; failure?: string; empty?: string }>(), {
  lineTo: undefined, fileTo: undefined, more: false, busy: false, failure: "", empty: "Rien n'est écrit.",
});
const who = defineModel<JournalWho>("who", { default: "all" });
defineEmits<{ older: [] }>();
const WHO: { id: JournalWho; label: string }[] = [{ id: "all", label: "Tout" }, { id: "director", label: "Le Directeur" }];
const days = computed(() => journalDays(props.lines, props.now));
</script>

<template>
  <div class="journal" data-test="card-journal">
    <BaseSegmented v-model="who" :options="WHO" label="Lignes montrées" />
    <BaseEmpty v-if="!lines.length">{{ who === "director" ? "Le Directeur n'a rien écrit ici." : empty }}</BaseEmpty>
    <section v-for="d in days" :key="d.day" class="journal__day">
      <h3>{{ d.label }}</h3>
      <ol>
        <li v-for="l in d.lines" :key="l.id" class="journal-line" :data-kind="l.kind" :data-director="l.actor === 'director' || undefined" :data-green="l.green || undefined">
          <time class="num" :datetime="l.at">{{ journalLineHour(l.at) }}</time>
          <span class="journal-line__icon"><UIcon :name="journalLineIcon(l)" /></span>
          <div class="journal-line__what">
            <!-- one line: Vue drops a blank that holds a line break between two elements -->
            <p><b>{{ l.actor_name }}</b> <template v-if="l.kind === 'artifact'">a déposé <a :href="fileTo?.(l)" target="_blank" rel="noopener" class="card-link">{{ l.text }}</a> <small>{{ l.label }}</small></template><template v-else>{{ journalLineText(l) }}</template> <BasePill v-if="l.kind === 'decision'" :tone="l.green ? 'ok' : 'bad'" outline>{{ l.green ? "verte" : "renvoyée à l'orchestrateur" }}</BasePill></p>
            <NuxtLink v-if="lineTo" :to="lineTo(l)" class="journal-line__card" data-test="card-line-card">n° {{ l.card }} · {{ l.card_title }}</NuxtLink>
            <blockquote v-if="l.note" class="journal-line__note">{{ l.note }}</blockquote>
          </div>
          <BasePill v-if="l.state_label" outline class="journal-line__state">{{ l.state_label }}</BasePill>
        </li>
      </ol>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div v-if="more" class="journal__more">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-history" label="Lignes plus anciennes" :loading="busy" data-test="card-journal-older" @click="$emit('older')" />
    </div>
  </div>
</template>
