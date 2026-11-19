// The functions of utils/format.ts that write text, bound to the reader's language for the components: no effect, they only read the locale.
export function useFormat() {
  const tongue = useTongue();
  return {
    dayTime: (at: string) => dayTime(at, tongue.value),
    duration: (start: string, end: string | null, now: number = Date.now()) => duration(start, end, now, tongue.value),
    lasting: (seconds: number) => lasting(seconds, tongue.value),
    ago: (iso: string | null | undefined, now: number = Date.now()) => ago(iso, now, tongue.value),
  };
}
