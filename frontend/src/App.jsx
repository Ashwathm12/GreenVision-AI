import { useEffect, useState } from "react";
import { Camera, UploadCloud } from "lucide-react";
import { comparePests, fetchModels, predictPest } from "./api/client";
import CameraCapture from "./components/CameraCapture";
import CompareView from "./components/CompareView";
import ControlsPanel from "./components/ControlsPanel";
import Header from "./components/Header";
import ImageUpload from "./components/ImageUpload";
import ResultsPanel from "./components/ResultsPanel";

export default function App() {
  const [darkMode, setDarkMode] = useState(() => {
    const stored = localStorage.getItem("lumipest-theme");
    if (stored) return stored === "dark";
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
  });

  const [models, setModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState("beetle");
  const [compareMode, setCompareMode] = useState(false);
  // The generic IP102 fallback produces lower scores than a task-trained model.
  // Start in a recall-oriented range; users can raise this for fewer false positives.
  const [confidence, setConfidence] = useState(0.05);

  const [inputMode, setInputMode] = useState("upload"); // upload | camera
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [result, setResult] = useState(null);
  const [compareResult, setCompareResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add("dark");
      localStorage.setItem("lumipest-theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("lumipest-theme", "light");
    }
  }, [darkMode]);

  useEffect(() => {
    let active = true;
    fetchModels()
      .then((data) => {
        if (!active) return;
        setModels(data.models || []);
        if (data.default_model) {
          setSelectedModel(data.default_model);
        }
      })
      .catch(() => {
        // Fallback options stay active if backend is still starting up
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  function handleFileSelect(nextFile) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(nextFile);
    setPreviewUrl(URL.createObjectURL(nextFile));
    setResult(null);
    setCompareResult(null);
    setError("");
  }

  function handleClear() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl("");
    setResult(null);
    setCompareResult(null);
    setError("");
  }

  async function runInferenceForFile(targetFile, useCompare = compareMode) {
    if (!targetFile) return;
    setLoading(true);
    setError("");
    try {
      if (useCompare) {
        const response = await comparePests({
          file: targetFile,
          conf: confidence,
        });
        setCompareResult(response);
      } else {
        const response = await predictPest({
          file: targetFile,
          model: selectedModel,
          conf: confidence,
        });
        setResult(response);
      }
    } catch (err) {
      setError(err?.message || "Failed to run pest detection.");
    } finally {
      setLoading(false);
    }
  }

  async function handleCameraCapture(capturedFile) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(capturedFile);
    setPreviewUrl(URL.createObjectURL(capturedFile));
    await runInferenceForFile(capturedFile, compareMode);
  }

  function handleToggleCompareMode(nextCompare) {
    setCompareMode(nextCompare);
    setError("");
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <Header
        models={models}
        selectedModel={selectedModel}
        onSelectModel={setSelectedModel}
        compareMode={compareMode}
        onToggleCompareMode={handleToggleCompareMode}
        darkMode={darkMode}
        onToggleDarkMode={() => setDarkMode((prev) => !prev)}
      />

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:py-8">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <section className="space-y-6 lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-5">
              <div className="mb-4 flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  1. Field Image Input
                </h2>
                <div className="inline-flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
                  <button
                    type="button"
                    onClick={() => setInputMode("upload")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      inputMode === "upload"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                        : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                    }`}
                  >
                    <UploadCloud className="h-3.5 w-3.5" />
                    Upload
                  </button>
                  <button
                    type="button"
                    onClick={() => setInputMode("camera")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      inputMode === "camera"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                        : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                    }`}
                  >
                    <Camera className="h-3.5 w-3.5" />
                    Camera
                  </button>
                </div>
              </div>

              {inputMode === "upload" ? (
                <ImageUpload
                  embedded
                  file={file}
                  previewUrl={previewUrl}
                  onFileSelect={handleFileSelect}
                  onClear={handleClear}
                />
              ) : (
                <CameraCapture onCapture={handleCameraCapture} loading={loading} />
              )}
            </div>

            <ControlsPanel
              confidence={confidence}
              onConfidenceChange={setConfidence}
              onRunDetection={() => runInferenceForFile(file, compareMode)}
              canRun={Boolean(file)}
              loading={loading}
              compareMode={compareMode}
            />
          </section>

          <section className="lg:col-span-7">
            {compareMode ? (
              <CompareView result={compareResult} loading={loading} error={error} />
            ) : (
              <ResultsPanel result={result} loading={loading} error={error} />
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
