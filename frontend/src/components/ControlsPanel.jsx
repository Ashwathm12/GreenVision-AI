import { Loader2, Minus, Play, Plus, SlidersHorizontal } from "lucide-react";

export default function ControlsPanel({
  confidence,
  onConfidenceChange,
  onRunDetection,
  canRun,
  loading,
  compareMode = false,
}) {
  function adjustConfidence(delta) {
    const next = Math.min(0.95, Math.max(0.01, Number((confidence + delta).toFixed(2))));
    onConfidenceChange(next);
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-5">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          <SlidersHorizontal className="h-4 w-4" />
          2. Detection Settings
        </h2>
      </div>

      <div className="space-y-4">
        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="confidence-slider"
              className="text-sm font-medium text-slate-700 dark:text-slate-200"
            >
              Confidence Threshold
            </label>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => adjustConfidence(-0.01)}
                disabled={confidence <= 0.01}
                aria-label="Decrease confidence threshold by 0.01"
                className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-12 rounded-md bg-slate-100 px-2 py-0.5 text-center font-mono text-xs font-semibold text-slate-800 dark:bg-slate-800 dark:text-slate-200">
                {confidence.toFixed(2)}
              </span>
              <button
                type="button"
                onClick={() => adjustConfidence(0.01)}
                disabled={confidence >= 0.95}
                aria-label="Increase confidence threshold by 0.01"
                className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
          <input
            id="confidence-slider"
            type="range"
            min="0.01"
            max="0.95"
            step="0.01"
            value={confidence}
            onChange={(e) => onConfidenceChange(parseFloat(e.target.value))}
            className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-emerald-600 dark:bg-slate-700"
          />
          <div className="mt-1 flex justify-between text-[11px] text-slate-400">
            <span>0.01 (More recall; may include false positives)</span>
            <span>0.95 (High precision)</span>
          </div>
          <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            The threshold is the minimum confidence for a box. Raising it filters weaker candidates; lowering it
            can add uncertain ones. Click Run Pest Detection after changing it.
          </p>
        </div>

        <button
          type="button"
          onClick={onRunDetection}
          disabled={!canRun || loading}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:focus:ring-offset-slate-900"
        >
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              {compareMode ? "Comparing Baseline vs GAN..." : "Running YOLO11 Detection..."}
            </>
          ) : (
            <>
              <Play className="h-4 w-4" />
              {compareMode ? "Compare Baseline vs GAN" : "Run Pest Detection"}
            </>
          )}
        </button>
      </div>
    </div>
  );
}
