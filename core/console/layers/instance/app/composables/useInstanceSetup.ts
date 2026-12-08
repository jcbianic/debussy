// The setup region's read and its act (ADR 0117): where the instance stands in its setup (GET /instance/setup), read as the page opens and
// after the act, never on a period (it reads files), and « Laisser l'intendant proposer ». The button does not launch: `open` shows the
// composer with a prepared request that names the Product; `ask` sends it, the proposal's subject is born and its page opens, where the
// Director carries on the conversation.
import { setupProduct } from "../utils/setup";

export function useInstanceSetup() {
  const api = useInstanceApi();
  const { t } = useI18n();
  const asyncData = useRead("instance-setup", () => api.setup().catch((e) => { if (isNotFound(e)) return null; throw e; }), { default: () => null });   // bare Debussy (404): no setup, nothing shown; any other failure is the region's to say
  const { data: setup, refresh, error } = asyncData;
  const composing = ref(false);   // whether the composer is open under the button
  const draft = ref("");
  const files = ref<File[]>([]);
  const asking = useAct();
  const open = () => {
    draft.value = t("instance.setup.ask.prime", { product: setup.value ? setupProduct(setup.value) : "" });
    files.value = [];
    composing.value = true;
  };
  const close = () => { composing.value = false; };
  const ask = () => asking.run(async () => {
    const told = await api.startSetup(draft.value, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    composing.value = false;
    await refresh();
    await navigateTo(sessionPath({ id: told.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, setup, error, refresh, composing, draft, files, open, close, ask, asking: asking.busy, askFailure: asking.failure };
}
