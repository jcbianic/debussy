export function useInstanceSteward() {
  const { upkeep, error, ready, draft, files, start, starting, startFailure } = useInstanceUpkeep();
  const sessions = computed(() => upkeep.value?.sessions ?? []);
  const born = computed(() => sessions.value.length > 0);
  const persona = computed(() => upkeep.value?.speaker ?? null);   // the newest subject's agent: the one the Director speaks to, not the steward's
  const agent = computed(() => upkeep.value?.steward ?? null);   // who holds the post, born or not
  return { ready, upkeep, error, sessions, born, persona, agent, draft, files, start, starting, startFailure };
}
