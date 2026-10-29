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
    <div className="bg-white border-b border-[#DCE2EA] px-6 py-2.5 overflow-x-auto scrollbar-none">
      <nav aria-label="Lifecycle progress" className="flex items-center gap-1 min-w-[760px]">
        {canonicalStages.map((stage, idx) => {
          const isCompleted = currentIndex > idx;
          const isCurrent = currentIndex === idx;
          const isUpcoming = currentIndex < idx || currentIndex === -1;

          return (
            <div key={stage} className="flex items-center flex-1">
              <div
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs transition-colors flex-1 ${
                  isCurrent
                    ? "bg-[#EDF3FF] text-[#1648D8] font-bold border border-[#1648D8]/30 shadow-xs"
                    : isCompleted
                    ? "text-[#166534] font-medium"
                    : "text-[#526174]/70 font-normal"
                }`}
              >
                {/* Status Icon */}
                <div
                  className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] flex-shrink-0 ${
                    isCurrent
                      ? "bg-[#1648D8] text-white"
                      : isCompleted
                      ? "bg-[#166534] text-white"
                      : "border border-gray-300 text-gray-400"
                  }`}
                >
                  {isCompleted ? "✓" : idx + 1}
                </div>

                <span className="truncate">{stageLabels[stage] || stage}</span>
              </div>

              {idx < canonicalStages.length - 1 && (
                <svg
                  className="w-4 h-4 mx-1 text-gray-300 flex-shrink-0"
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
