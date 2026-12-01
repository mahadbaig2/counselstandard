"use client";

import { FirmSettingsPanel } from "../firm-settings";
import { useWorkspace } from "../workspace-context";

export default function SettingsRoute() {
  const { firmId, setFirm } = useWorkspace();
  return <FirmSettingsPanel key={`settings-${firmId}`} firmId={firmId} onFirmUpdated={setFirm} />;
}
