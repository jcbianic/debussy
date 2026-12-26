import { setupProduct } from "../utils/setup";

export function useInstanceSetup() {
  const api = useInstanceApi();
  const { t } = useI18n();
  const asyncData = useRead(...readOf(instanceReads(api).setup()), { default: () => null });
  const { data: setup, refresh, error } = asyncData;
  const composing = ref(false);
  const draft = ref("");
  const files = ref<File[]>([]);
  const asking = useAct();
  const open = () => {
    draft.value = t("instance.setup.ask.prime", { product: setup.value ? setupProduct(setup.value) : "" });
    files.value = [];
    composing.value = true;
  };
  const close = () => { composing.value = false; };
  const lead = useLead();
  const ask = () => asking.run(async () => {
    const go = lead();
    const told = await api.startSetup(draft.value, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    composing.value = false;
    await refresh();
    await go(sessionPath({ id: told.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, setup, error, refresh, composing, draft, files, open, close, ask, asking: asking.busy, askFailure: asking.failure };
}
