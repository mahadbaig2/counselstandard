"use client";

import { canonicalStages, stageLabels } from "../../lib/crm";

interface StageProgressBarProps {
  currentStage: string;
  onSelectStage?: (stage: string) => void;
}

export function StageProgressBar({ currentStage }: StageProgressBarProps) {
  const currentIndex = canonicalStages.indexOf(
    currentStage as (typeof canonicalStages)[number]
  );

  return (
    <div className="bg-white border-b border-[#DCE2EA] px-6 py-2.5 overflow-x-auto">
      <nav aria-label="Enquiry stage progress" className="flex items-center gap-1 min-w-[680px]">
        {canonicalStages.map((stage, idx) => {
          const isCompleted = currentIndex > idx;
          const isCurrent = currentIndex === idx;

          return (
            <div key={stage} className="flex items-center flex-1 min-w-0">
              <div
                className={`flex items-center gap-1.5 px-2 py-1 rounded text-[11px] transition-colors flex-1 min-w-0 ${
                  isCurrent
                    ? "bg-[#EDF3FF] text-[#1648D8] font-bold border border-[#1648D8]/30 shadow-2xs"
                    : isCompleted
                    ? "text-[#166534] font-medium"
                    : "text-[#526174]/80 font-normal"
                }`}
              >
                <div
                  className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] flex-shrink-0 ${
                    isCurrent
                      ? "bg-[#1648D8] text-white"
                      : isCompleted
                      ? "bg-[#166534] text-white"
                      : "border border-[#CBD5E1] text-[#64748B]"
                  }`}
                >
                  {isCompleted ? "✓" : idx + 1}
                </div>

                <span className="truncate" title={stageLabels[stage] || stage}>
                  {stageLabels[stage] || stage}
                </span>
              </div>

              {idx < canonicalStages.length - 1 && (
                <svg
                  className="w-3.5 h-3.5 mx-0.5 text-[#CBD5E1] flex-shrink-0"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5l7 7-7 7" />
                </svg>
              )}
            </div>
          );
        })}
      </nav>
    </div>
  );
}
