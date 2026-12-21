import type { Ref } from "vue";
import { demandBoards, demandChoices, demandKind, demandReady, emptyDemand, type DemandAgent, type DemandBoard, type DemandForm } from "../utils/demand";
import type { Schemas } from "../utils/gateway.gen";

export interface DemandFresh { session: string; card: number }

export function useHomeDemand(i: { boards: Ref<readonly DemandBoard[]>; instance: Ref<boolean>; agents: Ref<readonly DemandAgent[]>; refresh: () => Promise<unknown> }) {
  const tongue = useTongue();
  const gateway = useGateway();
  const toast = useToast();
  const { t } = useI18n();
  const acting = useAct();
  const open = ref(false);
  const form = ref<DemandForm>(emptyDemand());
  const fresh = ref<DemandFresh | null>(null);
  const boards = computed(() => demandBoards(i.boards.value));
  const choices = computed(() => demandChoices({ boards: i.boards.value, instance: i.instance.value, agents: i.agents.value.length }, tongue.value));
  const show = () => { form.value = { ...emptyDemand(), kind: demandKind(choices.value), board: boards.value[0]?.id ?? "" }; acting.failure.value = ""; open.value = true; };
  const send = async (f: DemandForm): Promise<DemandFresh> => {
    if (f.kind === "board") return { session: (await gateway<Schemas["Told"]>(`/api/boards/${encodeURIComponent(f.board)}/steward`, { method: "POST", body: { text: f.text.trim(), new: true } })).session, card: 0 };
    if (f.kind === "instance") return { session: (await gateway<Schemas["Told"]>("/api/instance/sessions", { method: "POST", body: { text: f.text.trim() } })).session, card: 0 };
    const card = await gateway<Schemas["CardView"]>(`/api/agents/${encodeURIComponent(f.agent)}/learn`, { method: "POST", body: f.among === "last" ? { among: "last", last: f.last } : { among: f.among } });
    return { session: "", card: card.id };
  };
  const submit = async (): Promise<boolean> => {
    if (!demandReady(form.value)) return false;
    let made: DemandFresh | null = null;
    if (!(await acting.run(async () => { made = await send(form.value); }))) return false;
    open.value = false;
    form.value = emptyDemand();
    fresh.value = made;
    toast.add({ title: t("shell.home.demand.sent") });
    await i.refresh();
    return true;
  };
  return { open, form, choices, boards, agents: i.agents, fresh, show, submit, busy: acting.busy, failure: acting.failure };
}
