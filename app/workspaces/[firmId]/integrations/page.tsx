"use client";

import { use } from "react";
import { FirmIntegrations } from "../firm-integrations";

export default function IntegrationsRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmIntegrations key={`int-${firmId}`} firmId={firmId} />;
}
