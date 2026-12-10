import { Bug, Columns2, Moon, Scan, Sun } from "lucide-react";

export default function Header({
  models,
  selectedModel,
  onSelectModel,
  compareMode,
  onToggleCompareMode,
  darkMode,
  onToggleDarkMode,
}) {
  const activeModel = models.find((m) => m.key === selectedModel);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
            <Bug className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                LumiPest
              </h1>
              <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                {activeModel?.key === "beetle" ? "YOLOv8" : "YOLO11"}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Illumination-robust agricultural pest detection
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => onToggleCompareMode(false)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                !compareMode
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              <Scan className="h-3.5 w-3.5" />
              Single
            </button>
            <button
              type="button"
              onClick={() => onToggleCompareMode(true)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                compareMode
                  ? "bg-emerald-600 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" />
              Compare
            </button>
          </div>

          {!compareMode ? (
            <div className="flex items-center gap-2">
              <label
                htmlFor="model-select"
                className="hidden text-xs font-medium text-slate-500 dark:text-slate-400 sm:inline"
              >
                Model
              </label>
              <select
                id="model-select"
                value={selectedModel}
                onChange={(e) => onSelectModel(e.target.value)}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-800 shadow-sm outline-none transition focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
              >
                {models.length > 0 ? (
                  models.map((m) => (
                    <option key={m.key} value={m.key}>
                      {m.label}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="beetle">Beetle &amp; Larva Detector</option>
                    <option value="baseline">Baseline Pest Detector</option>
                    <option value="gan">GAN-Augmented Pest Detector</option>
                  </>
                )}
              </select>
              {activeModel?.using_placeholder && (
                <span
                  title={activeModel.description || "Using a public fallback model until custom LumiPest weights are added to /models"}
                  className="hidden rounded-md border border-amber-300/70 bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-700 dark:border-amber-700/50 dark:bg-amber-950/60 dark:text-amber-300 md:inline-block"
                >
                  {activeModel.key === "beetle" ? "Beetle fallback" : "IP102 fallback"}
                </span>
              )}
            </div>
          ) : (
            <span className="hidden rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300 sm:inline-block">
              Baseline vs GAN
            </span>
          )}

          <button
            type="button"
            onClick={onToggleDarkMode}
            aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"}
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
          >
            {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
