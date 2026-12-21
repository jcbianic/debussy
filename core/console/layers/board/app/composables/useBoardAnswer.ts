import type { AskReply } from "~/utils/receipt";

export function useBoardAnswer(refresh: () => Promise<unknown>) {
  const api = useBoardsApi();
  const toast = useToast();
  const { t } = useI18n();
  const acting = useAct();
  const fail = () => toast.add({ title: t("board.answer.refused"), description: acting.failure.value, color: "error" });
  const answer = async (card: number, reply: AskReply) => {
    let said = { told: "", why: "" };
    if (!(await acting.run(async () => { said = await api.answer(card, reply); }))) return fail();
    toast.add(said.told === "held" || (!said.told && said.why) ? { title: t("board.answer.notTold"), description: said.why } : { title: t("board.answer.sent") });
    await refresh();
  };
  const retell = async (card: number, line: number) => {
    let said = { name: "", outcome: "", why: "" };
    if (!(await acting.run(async () => { said = await api.retell(card, line); }))) return fail();
    toast.add(said.outcome === "held" ? { title: t("board.answer.notTold"), description: said.why } : { title: t("board.answer.again", { name: said.name }) });
    await refresh();
  };
  return { answer, retell, busy: acting.busy };
}
