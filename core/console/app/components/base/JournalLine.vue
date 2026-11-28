<script setup lang="ts">
// One fact of a journal (its hour is its episode's: said once there): its role's icon, who wrote it and what, a decision's note quoted, the state its owner was at (a pastille
// coloured by its step, always with its label). A deposit links to its file, which the page names (`fileTo`); the files a text was written with are linked
// below it, each at the address the page gives (`attachmentTo`), an image drawn as one.
import type { JournalAttachment, JournalLine } from "~/utils/journal";
import { isDirectorKey } from "../../utils/role.ts";

defineProps<{ line: JournalLine; fileTo?: (line: JournalLine) => string; attachmentTo?: (line: JournalLine, file: JournalAttachment) => string }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <li class="journal-line" :data-kind="line.kind" :data-director="isDirectorKey(line.actor) || undefined" :data-role="line.role" :data-green="line.tone === 'green' || undefined">
    <span class="journal-line__icon"><UIcon :name="journalLineIcon(line)" /></span>
    <div class="journal-line__what">
      <!-- one line: Vue drops a blank that holds a line break between two elements -->
      <p><b>{{ line.actor_name }}</b> <template v-if="line.role === 'attaches' && line.file">{{ t('shell.journal.deposited') }} <a :href="fileTo?.(line)" target="_blank" rel="noopener" class="card-link">{{ line.text }}</a> <small>{{ line.file.label }}</small></template><template v-else>{{ journalLineText(line, tongue) }}</template> <BasePill v-if="line.role === 'judges'" :tone="line.tone === 'green' ? 'ok' : 'bad'" outline>{{ line.tone === "green" ? t('shell.journal.green') : t('shell.journal.sentBack') }}</BasePill></p>
      <blockquote v-if="line.note" class="journal-line__note">{{ line.note }}</blockquote>
      <ul v-if="line.files.length" class="journal-line__files">
        <li v-for="f in line.files" :key="f.name">
          <a v-if="attachmentTo" :href="attachmentTo(line, f)" target="_blank" rel="noopener" class="card-link" data-test="line-file"><img v-if="f.image" :src="attachmentTo(line, f)" :alt="attachedName(f.name)" loading="lazy">{{ attachedName(f.name) }}</a>
          <b v-else data-test="line-file">{{ attachedName(f.name) }}</b>
        </li>
      </ul>
    </div>
    <BasePill v-if="line.state_label" outline class="journal-line__state"><i class="journal-state-dot" :data-step="journalStateStep(line) ?? undefined" aria-hidden="true" />{{ line.state_label }}</BasePill>
  </li>
</template>
