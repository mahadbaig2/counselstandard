"use client";

import { use } from "react";
import { FirmTeam } from "../firm-team";

export default function TeamRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmTeam key={`team-${firmId}`} firmId={firmId} />;
}
