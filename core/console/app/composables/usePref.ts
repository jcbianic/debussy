export function usePref<T extends string | boolean | Record<string, boolean | string | number> | null>(name: string, fallback: T) {
  return useCookie<T>(name, { default: () => fallback, maxAge: 60 * 60 * 24 * 365 });
}
