import { useRef, useState } from "react";
import {
  AlertCircle,
  Bug,
  Columns2,
  Download,
  MoveHorizontal,
  SunMedium,
  Timer,
} from "lucide-react";

const LIGHTING_BADGE_STYLES = {
  low: "bg-indigo-100 text-indigo-800 dark:bg-indigo-950/70 dark:text-indigo-300",
  normal: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300",
  high: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300",
};

function formatPercent(val) {
  if (val === null || val === undefined) return "—";
  return `${(val * 100).toFixed(1)}%`;
}

function formatDiff(val, suffix = "", scale = 1) {
  if (val === null || val === undefined) return "—";
  const scaled = val * scale;
  const sign = scaled > 0 ? "+" : "";
  return `${sign}${scale === 100 ? scaled.toFixed(1) : scaled}${suffix}`;
}

function diffBadgeClass(val) {
  if (val === null || val === undefined || val === 0) {
    return "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300";
  }
  return val > 0
    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
    : "bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300";
}

function downloadBase64Png(b64, filename) {
  const link = document.createElement("a");
  link.href = `data:image/png;base64,${b64}`;
  link.download = filename;
  link.click();
}

function SplitImageCompare({ baseline, gan }) {
  const containerRef = useRef(null);
  const [splitPercent, setSplitPercent] = useState(50);
  const [dragging, setDragging] = useState(false);

  function updateFromClientX(clientX) {
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0) return;
    const raw = ((clientX - rect.left) / rect.width) * 100;
    setSplitPercent(Math.min(100, Math.max(0, Math.round(raw * 10) / 10)));
  }

  function onPointerDown(e) {
    e.preventDefault();
    setDragging(true);
    e.currentTarget.setPointerCapture?.(e.pointerId);
    updateFromClientX(e.clientX);
  }

  function onPointerMove(e) {
    if (!dragging) return;
    updateFromClientX(e.clientX);
  }

  function onPointerUp(e) {
    if (!dragging) return;
    setDragging(false);
    e.currentTarget.releasePointerCapture?.(e.pointerId);
  }

  function onKeyDown(e) {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setSplitPercent((prev) => Math.max(0, prev - 2));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setSplitPercent((prev) => Math.min(100, prev + 2));
    }
  }

  return (
    <div className="space-y-2.5">
      <div
        ref={containerRef}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        className="relative select-none overflow-hidden rounded-xl border border-slate-200 bg-slate-950 touch-none cursor-ew-resize dark:border-slate-700"
      >
        {/* Right / Base Layer: GAN-Augmented */}
        <img
          src={`data:image/png;base64,${gan.annotated_image}`}
          alt="GAN-augmented YOLO11 detections"
          draggable={false}
          className="block max-h-[26rem] w-full object-contain pointer-events-none select-none"
        />

        {/* Left / Clipped Overlay Layer: Baseline */}
        <img
          src={`data:image/png;base64,${baseline.annotated_image}`}
          alt="Baseline YOLO11 detections"
          draggable={false}
          style={{ clipPath: `inset(0 ${100 - splitPercent}% 0 0)` }}
          className="absolute inset-0 h-full w-full object-contain pointer-events-none select-none"
        />

        {/* Corner Model Labels */}
        <span className="pointer-events-none absolute left-2.5 top-2.5 rounded-md bg-slate-900/80 px-2 py-1 text-[11px] font-semibold text-white backdrop-blur-sm">
          Baseline ({baseline.pest_count})
        </span>
        <span className="pointer-events-none absolute right-2.5 top-2.5 rounded-md bg-emerald-700/85 px-2 py-1 text-[11px] font-semibold text-white backdrop-blur-sm">
          GAN ({gan.pest_count})
        </span>

        {/* Draggable Vertical Divider Line + Handle */}
        <div
          role="slider"
          tabIndex={0}
          aria-label="Comparison split divider"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(splitPercent)}
          onKeyDown={onKeyDown}
          style={{ left: `${splitPercent}%` }}
          className="absolute inset-y-0 z-10 -translate-x-1/2 flex items-center justify-center focus:outline-none"
        >
          <div className="h-full w-0.5 bg-white shadow-[0_0_8px_rgba(0,0,0,0.6)]" />
          <div className="absolute flex h-9 w-9 items-center justify-center rounded-full border-2 border-white bg-emerald-600 text-white shadow-lg transition-transform hover:scale-105">
            <MoveHorizontal className="h-4 w-4" />
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setSplitPercent(100)}
            className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
          >
            Baseline Only
          </button>
          <button
            type="button"
            onClick={() => setSplitPercent(50)}
            className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
          >
            50 / 50
          </button>
          <button
            type="button"
            onClick={() => setSplitPercent(0)}
            className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
          >
            GAN Only
          </button>
        </div>
        <span className="font-mono text-slate-500 dark:text-slate-400">
          Split: {Math.round(splitPercent)}% Baseline / {Math.round(100 - splitPercent)}% GAN
        </span>
      </div>
    </div>
  );
}

export default function CompareView({ result, loading, error }) {
  const summary = result?.summary;
  const baseline = result?.baseline;
  const gan = result?.gan;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          <Columns2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          3. Baseline vs GAN Split Comparison
        </h2>

        {result && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() =>
                downloadBase64Png(baseline.annotated_image, `green-vision-ai-baseline-${Date.now()}.png`)
              }
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <Download className="h-3.5 w-3.5" />
              Baseline PNG
            </button>
            <button
              type="button"
              onClick={() =>
                downloadBase64Png(gan.annotated_image, `green-vision-ai-gan-${Date.now()}.png`)
              }
              className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
            >
              <Download className="h-3.5 w-3.5" />
              GAN PNG
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="space-y-4 animate-pulse">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="h-20 rounded-xl bg-slate-100 dark:bg-slate-800" />
            <div className="h-20 rounded-xl bg-slate-100 dark:bg-slate-800" />
            <div className="h-20 rounded-xl bg-slate-100 dark:bg-slate-800" />
          </div>
          <div className="h-72 rounded-xl bg-slate-100 dark:bg-slate-800" />
          <div className="h-28 rounded-xl bg-slate-100 dark:bg-slate-800" />
        </div>
      )}

      {!loading && !result && (
        <div className="flex min-h-[340px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/50 px-6 text-center dark:border-slate-800 dark:bg-slate-950/40">
          <Columns2 className="mb-3 h-10 w-10 text-slate-300 dark:text-slate-700" />
          <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
            Ready for side-by-side comparison
          </p>
          <p className="mt-1 max-w-sm text-xs text-slate-400 dark:text-slate-500">
            Upload or capture an image and click &ldquo;Compare Baseline vs GAN&rdquo; to inspect
            both models with an interactive split-view slider.
          </p>
        </div>
      )}

      {!loading && result && (
        <div className="space-y-5">
          {/* Summary Metric Cards */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span className="inline-flex items-center gap-1.5">
                  <Bug className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  Detection Count
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold ${diffBadgeClass(
                    summary.count_diff
                  )}`}
                >
                  {formatDiff(summary.count_diff)}
                </span>
              </div>
              <p className="mt-1.5 text-lg font-bold text-slate-900 dark:text-white">
                {summary.baseline_count}{" "}
                <span className="text-xs font-normal text-slate-400">vs</span> {summary.gan_count}
              </p>
              <p className="text-[11px] text-slate-400">Baseline vs GAN</p>
            </div>

            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>Mean Confidence</span>
                <span
                  className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold ${diffBadgeClass(
                    summary.avg_conf_diff
                  )}`}
                >
                  {formatDiff(summary.avg_conf_diff, "%", 100)}
                </span>
              </div>
              <p className="mt-1.5 text-lg font-bold text-slate-900 dark:text-white">
                {formatPercent(summary.baseline_avg_conf)}{" "}
                <span className="text-xs font-normal text-slate-400">vs</span>{" "}
                {formatPercent(summary.gan_avg_conf)}
              </p>
              <p className="text-[11px] text-slate-400">GAN confidence delta</p>
            </div>

            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                <SunMedium className="h-3.5 w-3.5 text-amber-500" />
                Lighting &amp; Latency
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <span
                  className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold capitalize ${
                    LIGHTING_BADGE_STYLES[result.lighting_label] || LIGHTING_BADGE_STYLES.normal
                  }`}
                >
                  {result.lighting_label}
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  {result.mean_brightness.toFixed(0)}/255
                </span>
              </div>
              <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
                <Timer className="h-3 w-3" />
                {baseline.inference_ms.toFixed(0)}ms vs {gan.inference_ms.toFixed(0)}ms
              </p>
            </div>
          </div>

          {/* Interactive Split-View Divider */}
          <SplitImageCompare baseline={baseline} gan={gan} />

          {/* Class Breakdown Table */}
          {summary.class_breakdown.length > 0 && (
            <div className="overflow-hidden rounded-xl border border-slate-200 dark:border-slate-800">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Class</th>
                      <th className="px-4 py-2.5 font-semibold">Baseline</th>
                      <th className="px-4 py-2.5 font-semibold">GAN</th>
                      <th className="px-4 py-2.5 font-semibold">Conf Diff</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {summary.class_breakdown.map((row) => (
                      <tr key={row.class_name} className="bg-white dark:bg-slate-900">
                        <td className="px-4 py-2.5 font-medium capitalize text-slate-900 dark:text-slate-100">
                          {row.class_name}
                        </td>
                        <td className="px-4 py-2.5 font-mono text-xs text-slate-600 dark:text-slate-300">
                          {row.baseline_count} ({formatPercent(row.baseline_avg_conf)})
                        </td>
                        <td className="px-4 py-2.5 font-mono text-xs text-slate-600 dark:text-slate-300">
                          {row.gan_count} ({formatPercent(row.gan_avg_conf)})
                        </td>
                        <td className="px-4 py-2.5">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 font-mono text-xs font-semibold ${diffBadgeClass(
                              row.conf_diff
                            )}`}
                          >
                            {formatDiff(row.conf_diff, "%", 100)}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Side-by-Side Raw Detections */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {[
              { title: baseline.model_label, data: baseline },
              { title: gan.model_label, data: gan },
            ].map(({ title, data }) => (
              <div
                key={data.model}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-800/40"
              >
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                    {title}
                  </h3>
                  <span className="text-xs text-slate-500 dark:text-slate-400">
                    {data.pest_count} found
                  </span>
                </div>
                {data.detections.length === 0 ? (
                  <p className="text-xs text-slate-400">No detections above threshold.</p>
                ) : (
                  <ul className="space-y-1.5">
                    {data.detections.map((det, idx) => (
                      <li
                        key={`${data.model}-${det.class_name}-${idx}`}
                        className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 text-xs shadow-sm dark:bg-slate-900"
                      >
                        <span className="font-medium capitalize text-slate-800 dark:text-slate-100">
                          {det.class_name}
                        </span>
                        <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                          {(det.confidence * 100).toFixed(1)}%
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
