<script setup lang="ts">
// A journal, as the V4 drew a card's: by day, the newest first; each line its hour, its role's icon, who wrote it and what, the state its
// owner was at, a decision's note quoted. It shows what a line belongs to (a card's number and title, a board's name) when that is not
// the scope the page reads (`scope`: the card's page shows none; a board's, its cards; the instance's, all). The links are the page's
// (props in, nothing read, nothing navigated here): `lineTo`, where the owner of a line leads (empty: nowhere, the name alone); `fileTo`,
// the file a deposit holds. Whose lines it shows (`who`) is the caller's, read by the gateway; older lines are asked for (`older`)
// while `more`.
import type { JournalLine, JournalWho } from "~/utils/journal";

const props = withDefaults(defineProps<{ lines: readonly JournalLine[]; now: number; scope: string; lineTo?: (line: JournalLine) => string; fileTo?: (line: JournalLine) => string; more?: boolean; busy?: boolean; failure?: string; empty?: string }>(), {
  lineTo: undefined, fileTo: undefined, more: false, busy: false, failure: "", empty: "Rien n'est écrit.",
});
const who = defineModel<JournalWho>("who", { default: "all" });
defineEmits<{ older: [] }>();
const WHO: { id: JournalWho; label: string }[] = [{ id: "all", label: "Tout" }, { id: "director", label: "Le Directeur" }];
const days = computed(() => journalDays(props.lines, props.now));
/** What a line belongs to, in words: a card by its number and title, anything else by its name. */
const ownerText = (l: JournalLine) => (journalOwner(l).kind === "card" ? `n° ${journalOwner(l).ref} · ${l.owner_name}` : l.owner_name || journalOwner(l).ref);
</script>

<template>
<div class="journal" data-test="card-journal">
    <BaseSegmented v-model="who" :options="WHO" label="Lignes montrées" />
    <BaseEmpty v-if="!lines.length">{{ who === "director" ? "Le Directeur n'a rien écrit ici." : empty }}</BaseEmpty>
    <section v-for="d in days" :key="d.day" class="journal__day">
      <h3>{{ d.label }}</h3>
      <ol>
        <li v-for="l in d.lines" :key="l.id" class="journal-line" :data-kind="l.kind" :data-director="l.actor === 'director' || undefined" :data-role="l.role" :data-green="l.tone === 'green' || undefined">
          <time class="num" :datetime="l.at">{{ journalLineHour(l.at) }}</time>
          <span class="journal-line__icon"><UIcon :name="journalLineIcon(l)" /></span>
          <div class="journal-line__what">
            <!-- one line: Vue drops a blank that holds a line break between two elements -->
            <p><b>{{ l.actor_name }}</b> <template v-if="l.role === 'attaches' && l.file">a déposé <a :href="fileTo?.(l)" target="_blank" rel="noopener" class="card-link">{{ l.text }}</a> <small>{{ l.file.label }}</small></template><template v-else>{{ journalLineText(l) }}</template> <BasePill v-if="l.role === 'judges'" :tone="l.tone === 'green' ? 'ok' : 'bad'" outline>{{ l.tone === "green" ? "verte" : "renvoyée à l'orchestrateur" }}</BasePill></p>
            <template v-if="l.owner !== scope">
              <NuxtLink v-if="lineTo?.(l)" :to="lineTo(l)" class="journal-line__card" data-test="card-line-card">{{ ownerText(l) }}</NuxtLink>
              <span v-else class="journal-line__card" data-test="card-line-card">{{ ownerText(l) }}</span>
            </template>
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
