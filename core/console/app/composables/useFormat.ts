// The reader's time zone, and the formatters bound to it. It has no effect (it reads a state, it reads nothing and acts on nothing), so a
// presenter may call it. `useZone()` is TRANSITION (card 73): pinned to « UTC », the ledger's, until the last ticket of the card gives it
// the browser's zone, read from a cookie by the server rendering. The functions are utils/format.ts's, the only file that reads a zone.
export function useZone() {
  return useState<string>("zone", () => "UTC");
}

export function useFormat() {
  const zone = useZone();
  return {
    zone,
    hour: (iso: string | null | undefined) => hour(iso, zone.value),
    shortTime: (iso: string | null | undefined) => shortTime(iso, zone.value),
    dayTime: (at: string | number) => dayTime(at, zone.value),
  };
}
