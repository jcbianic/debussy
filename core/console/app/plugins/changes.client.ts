// Not on `/login`: the gateway refuses the stream until the Director is in. The feed starts from the mark the server's render was read at (useGateway), if it has one: a first mark that says the same wakes no read.
export default defineNuxtPlugin(() => {
  const router = useRouter();
  const rendered = useState<string | null>(RENDER_MARK, () => null).value;
  if (rendered) LEDGER.seed(rendered);
  const open = streaming(LEDGER, () => new EventSource("/api/changes"), () => router.currentRoute.value.path !== "/login");
  router.afterEach(() => open());
  open();
});
