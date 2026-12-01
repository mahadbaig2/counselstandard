"use client";

import { use } from "react";
import { FirmWebsiteIntake } from "../firm-website-intake";

export default function IntakeRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmWebsiteIntake key={`intake-${firmId}`} firmId={firmId} />;
}
