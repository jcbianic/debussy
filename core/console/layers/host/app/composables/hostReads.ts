// The machine's read, written once: its composable holds it, and the server asks it ahead of every page (`readAhead`, plugins/first.server.ts).
export const hostReads = (api = useHostApi()) => ({
  now: () => ({ key: "host", fetch: () => api.now(), outside: true }),
});
