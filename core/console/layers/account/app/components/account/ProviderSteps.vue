<script setup lang="ts">
// The three steps of a connection, numbered: each to come, under way, done or failed, with its advice (said) and, below, what the person does
// (a slot per step). Presenter: the section says the words and the states.
import type { StepState } from "../../utils/accountProvider";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

export interface Step { title: string; said?: string; state: StepState }
defineProps<{ steps: Step[] }>();
const { t } = useI18n();
const tongue = useTongue();
const SAID: Record<StepState, MessageKey> = { wait: tk("account.step.sr.wait"), current: tk("account.step.sr.current"), busy: tk("account.step.sr.busy"), done: tk("account.step.sr.done"), failed: tk("account.step.sr.failed") };
</script>

<template>
  <ol class="steps" :aria-label="t('account.step.label')" data-test="provider-steps">
    <li v-for="(s, i) in steps" :key="i" class="step" :data-state="s.state" :data-test="`provider-step-${i + 1}`"
        :aria-current="s.state === 'current' || s.state === 'busy' ? 'step' : undefined">
      <span class="step__mark" aria-hidden="true">
        <UIcon v-if="s.state === 'done'" name="i-lucide-check" class="icon-s" />
        <UIcon v-else-if="s.state === 'failed'" name="i-lucide-circle-alert" class="icon-s" />
        <UIcon v-else-if="s.state === 'busy'" name="i-lucide-loader-circle" class="icon-s spin" />
        <template v-else>{{ i + 1 }}</template>
      </span>
      <div class="step__main">
        <p class="step__title">{{ s.title }}<span class="sr-only"> ({{ tongue.label(SAID[s.state]) }})</span></p>
        <p v-if="s.said" class="step__said">{{ s.said }}</p>
        <slot :name="`step-${i + 1}`" />
      </div>
    </li>
  </ol>
</template>
