import {
  AlertCircle,
  Bug,
  Clock,
  Download,
  Image as ImageIcon,
  SunMedium,
} from "lucide-react";

const LIGHTING_BADGE_STYLES = {
  low:
    "bg-indigo-100 text-indigo-800 dark:bg-indigo-950/70 dark:text-indigo-300",
  normal:
    "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300",
  high: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300",
};

export default function ResultsPanel({ result, loading, error }) {
  function handleDownload() {
    if (!result?.annotated_image) return;
    const link = document.createElement("a");
    link.href = `data:image/png;base64,${result.annotated_image}`;
    link.download = `green-vision-ai-${result.model}-${Date.now()}.png`;
    link.click();
  }

  return (
    <div className="results-panel rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-5">
      <div className="mb-4 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          3. Detection Results
        </h2>
        {result?.annotated_image && (
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            <Download className="h-3.5 w-3.5" />
            Download PNG
          </button>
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
          <div className="grid grid-cols-3 gap-3">
            <div className="h-16 rounded-xl bg-slate-100 dark:bg-slate-800" />
            <div className="h-16 rounded-xl bg-slate-100 dark:bg-slate-800" />
            <div className="h-16 rounded-xl bg-slate-100 dark:bg-slate-800" />
          </div>
          <div className="h-64 rounded-xl bg-slate-100 dark:bg-slate-800" />
          <div className="h-28 rounded-xl bg-slate-100 dark:bg-slate-800" />
        </div>
      )}

      {!loading && !result && (
        <div className="flex min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/50 px-6 text-center dark:border-slate-800 dark:bg-slate-950/40">
          <ImageIcon className="mb-3 h-10 w-10 text-slate-300 dark:text-slate-700" />
          <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
            No detection run yet
          </p>
          <p className="mt-1 max-w-xs text-xs text-slate-400 dark:text-slate-500">
            Upload an image to run a multi-model scan and inspect annotated
            boxes, lighting classification, and confidence scores.
          </p>
        </div>
      )}

      {!loading && result && (
        <div className="space-y-4">
          <div className="results-metrics grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="result-metric rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                <Bug className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                Pest Count
              </div>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {result.pest_count}
              </p>
            </div>

            <div className="result-metric rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                <SunMedium className="h-3.5 w-3.5 text-amber-500" />
                Detected Lighting
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <span
                  className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                    LIGHTING_BADGE_STYLES[result.lighting_label] ||
                    LIGHTING_BADGE_STYLES.normal
                  }`}
                >
                  {result.lighting_label}
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  {result.mean_brightness.toFixed(0)} / 255
                </span>
              </div>
            </div>

            <div className="result-metric rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
              <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                <Clock className="h-3.5 w-3.5 text-sky-500" />
                Inference Time
              </div>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {result.inference_ms.toFixed(1)}
                <span className="ml-1 text-xs font-normal text-slate-500">
                  ms
                </span>
              </p>
            </div>
          </div>

          <div className="result-image overflow-hidden rounded-xl border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-950">
            <img
              src={`data:image/png;base64,${result.annotated_image}`}
              alt="Annotated detection result"
              className="max-h-[520px] w-full object-contain"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span>
              Model:{" "}
              <strong className="text-slate-700 dark:text-slate-200">
                {result.model_label}
              </strong>
              {result.using_placeholder ? " (public fallback weights)" : ""}
            </span>
            <span>
              Resized input: {result.image_width} &times;{" "}
              {result.image_height}px
            </span>
          </div>
          {result.models_used?.length > 0 && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Models checked: {result.models_used.join(", ")}
            </p>
          )}

          {result.using_placeholder && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
              {result.fallback_description ||
                "A public fallback model is being used instead of your trained Green Vision AI weights. Confirm detections visually and add your trained model weights for your target classes."}
            </div>
          )}

          <div className="overflow-hidden rounded-xl border border-slate-200 dark:border-slate-800">
            {result.detections.length === 0
              ? (
                <div className="bg-slate-50 px-4 py-5 text-center text-sm text-slate-600 dark:bg-slate-800/40 dark:text-slate-300">
                  {result.using_placeholder
                    ? `No ${
                      result.model === "beetle" ? "beetle" : "pest"
                    } boxes passed the current threshold. This fallback result does not confirm that the image is pest-free. Try a closer, sharper crop or use weights trained for these pest classes.`
                    : "No detections passed the confidence threshold. Lower it with the minus button to include weaker candidates, or check that these pest classes are present in the model's training data."}
                </div>
              )
              : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                      <tr>
                        <th className="px-4 py-2.5 font-semibold">Class</th>
                        <th className="px-4 py-2.5 font-semibold">
                          Confidence
                        </th>
                        <th className="px-4 py-2.5 font-semibold">
                          Bounding Box (xyxy)
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {result.detections.map((det, idx) => (
                        <tr
                          key={`${det.class_name}-${idx}`}
                          className="bg-white dark:bg-slate-900"
                        >
                          <td className="px-4 py-2.5 font-medium capitalize text-slate-900 dark:text-slate-100">
                            {det.class_name}
                          </td>
                          <td className="px-4 py-2.5">
                            <div className="flex items-center gap-2">
                              <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                                <div
                                  className="h-full rounded-full bg-emerald-500"
                                  style={{
                                    width: `${
                                      Math.min(100, det.confidence * 100)
                                    }%`,
                                  }}
                                />
                              </div>
                              <span className="font-mono text-xs font-semibold text-slate-700 dark:text-slate-200">
                                {(det.confidence * 100).toFixed(1)}%
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-xs text-slate-500 dark:text-slate-400">
                            [{det.box.map((n) => Math.round(n)).join(", ")}]
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
          </div>
        </div>
      )}
    </div>
  );
}
