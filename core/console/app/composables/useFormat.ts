// The reader's time zone and language, and the formatters bound to them. It has no effect (it reads a state and a cookie, and acts on nothing), so a
// presenter may call it. The server renders with the zone its request's cookie `debussy-zone` names (the machine's own without one) and the payload
// hands that same value to the browser, so both draw alike; only once hydrated does `plugins/zone.client.ts` give the state the browser's zone.

export function useZoneCookie() {
  return useCookie<string | null>("debussy-zone", { default: () => null, maxAge: 60 * 60 * 24 * 365, path: "/", sameSite: "lax" });
}

export function useZone() {
  return useState<string>("zone", () => zoneOr(useZoneCookie().value, localZone()));
}

export function useFormat() {
  const zone = useZone();
  const tongue = useTongue();
  return {
    zone,
    hour: (iso: string | null | undefined) => hour(iso, zone.value),
    shortTime: (iso: string | null | undefined, now?: number) => shortTime(iso, zone.value, tongue.value, now),
    shortDay: (iso: string | null | undefined) => shortDay(iso, zone.value, tongue.value),
    dayTime: (at: string | number) => dayTime(at, zone.value, tongue.value),
    duration: (start: string, end: string | null, now: number) => duration(start, end, now, tongue.value),
    lasting: (seconds: number) => lasting(seconds, tongue.value),
    elapsed: (start: string, end: string | null, now: number) => elapsed(start, end, now, tongue.value),
    usd: (n: number) => usd(n, tongue.value),
    decimal: (n: number) => decimal(n, tongue.value),
    whole: (n: number) => whole(n, tongue.value),
    ago: (iso: string | null | undefined, now: number) => ago(iso, now, tongue.value),
  };
}
