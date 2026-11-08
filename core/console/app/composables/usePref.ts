// Une préférence de la coque mémorisée un an dans un cookie.
export function usePref<T extends string | boolean>(name: string, fallback: T) {
  return useCookie<T>(name, { default: () => fallback, maxAge: 60 * 60 * 24 * 365 });
}
