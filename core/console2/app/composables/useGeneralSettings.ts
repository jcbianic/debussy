// Les réglages « Général » de l'instance, lus au cœur (`GET /api/settings/schema` et `/api/settings`, lecture seule) quand `on` devient vrai.
import type { EffectiveSettingsView, SettingsSchemaView } from "@contract";
import type { SettingRow } from "~/utils/settings";

export function useGeneralSettings(on: Ref<boolean>) {
  const gw = useGateway();
  const rows = ref<SettingRow[] | null>(null);
  const error = ref("");
  async function read() {
    try {
      const [schema, settings] = await Promise.all([gw.get<SettingsSchemaView>("/api/settings/schema"), gw.get<EffectiveSettingsView>("/api/settings")]);
      rows.value = settingRows(schema, settings, "general");
      error.value = "";
    } catch (e) {
      rows.value = null;
      error.value = httpMessage(e);
    }
  }
  onMounted(() => watch(on, (now) => { if (now) void read(); }, { immediate: true }));
  return { rows, error };
}
