// The day the network page shows (card 671): the one its address asks, else the one it holds. The held day passes to the new one at
// midnight only for who follows the live end: who stepped back is never brought on (the cadrage).
export function useBoardDayShown(asked: () => string, today: () => string, live: () => boolean) {
  const held = ref(today());
  watch(today, (to) => { if (live()) held.value = to; }, { flush: "sync" });
  return { day: computed(() => asked() || held.value), take: (day: string) => { held.value = day; } };
}
