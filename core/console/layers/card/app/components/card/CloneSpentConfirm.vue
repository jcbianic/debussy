<script setup lang="ts">
// The confirmation of a tidy (card 554, T2): the worktrees that go and those their card keeps, and what stays whatever happens. Cancel has the
// focus; it sends nothing: it emits `confirm` or `cancel`. Presenter: the region holds the phase, the names shown are the ones it will send.
import type { CloneBranch } from "../../utils/cardClone.ts";

const props = defineProps<{ open: boolean; removable: readonly CloneBranch[]; kept: readonly CloneBranch[]; busy?: boolean }>();
const emit = defineEmits<{ confirm: []; cancel: [] }>();
const { t } = useI18n();
const isOpen = computed({ get: () => props.open, set: (v: boolean) => { if (!v) emit("cancel"); } });
</script>

<template>
  <UModal v-if="open" v-model:open="isOpen" :title="t('card.clone.spent.confirm.title', { n: removable.length }, removable.length)">
    <template #body>
      <div class="clone-spent-confirm" data-test="clone-spent-confirm">
        <div class="clone-spent-confirm__cols">
          <section>
            <h3>{{ t("card.clone.spent.confirm.removed", { n: removable.length }, removable.length) }}</h3>
            <ul data-test="clone-spent-confirm-removed">
              <li v-for="b in removable" :key="b.name"><code :title="b.worktree">{{ b.name }}</code><span v-if="b.card" class="clone-spent__card"> #{{ b.card }}</span></li>
            </ul>
          </section>
          <section v-if="kept.length">
            <h3>{{ t("card.clone.spent.confirm.kept", { n: kept.length }, kept.length) }}</h3>
            <ul data-test="clone-spent-confirm-kept">
              <li v-for="b in kept" :key="b.name"><code :title="b.worktree">{{ b.name }}</code><span v-if="b.card" class="clone-spent__card"> #{{ b.card }}</span></li>
            </ul>
          </section>
        </div>
        <p class="clone-spent-confirm__safety" data-test="clone-spent-confirm-safety">{{ t("card.clone.spent.confirm.safety") }}</p>
        <div class="clone-spent-confirm__acts">
          <UButton :label="t('card.clone.spent.confirm.cancel')" color="neutral" variant="outline" autofocus data-test="clone-spent-confirm-cancel" @click="emit('cancel')" />
          <UButton :label="t('card.clone.spent.confirm.ok', { n: removable.length }, removable.length)" color="primary" :loading="busy" data-test="clone-spent-confirm-ok" @click="emit('confirm')" />
        </div>
      </div>
    </template>
  </UModal>
</template>
