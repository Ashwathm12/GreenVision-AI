import { useRef, useState } from "react";
import { ImagePlus, Trash2, UploadCloud } from "lucide-react";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp", "image/bmp"];

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ImageUpload({ file, previewUrl, onFileSelect, onClear, embedded = false }) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState("");

  function handleIncomingFile(candidate) {
    if (!candidate) return;
    if (!candidate.type.startsWith("image/") && !ACCEPTED_TYPES.includes(candidate.type)) {
      setValidationError("Please choose a valid image file (JPEG, PNG, WebP, or BMP).");
      return;
    }
    if (candidate.size > 15 * 1024 * 1024) {
      setValidationError("Image exceeds the 15 MB size limit.");
      return;
    }
    setValidationError("");
    onFileSelect(candidate);
  }

  function onDrop(e) {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    handleIncomingFile(dropped);
  }

  const content = (
    <>
      {!embedded ? (
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            1. Field Image Input
          </h2>
          {file && (
            <button
              type="button"
              onClick={() => {
                setValidationError("");
                onClear();
              }}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-rose-600 transition hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          )}
        </div>
      ) : (
        file && (
          <div className="mb-2 flex justify-end">
            <button
              type="button"
              onClick={() => {
                setValidationError("");
                onClear();
              }}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-rose-600 transition hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          </div>
        )
      )}

      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          handleIncomingFile(e.target.files?.[0]);
          e.target.value = "";
        }}
      />

      {!previewUrl ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={onDrop}
          className={`flex w-full flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
            isDragging
              ? "border-emerald-500 bg-emerald-50/70 dark:border-emerald-400 dark:bg-emerald-950/30"
              : "border-slate-300 bg-slate-50/70 hover:border-emerald-400 hover:bg-slate-100/70 dark:border-slate-700 dark:bg-slate-800/40 dark:hover:border-emerald-500"
          }`}
        >
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-400">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
            Drag &amp; drop a crop or pest photo
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            or tap to browse (JPEG, PNG, WebP up to 15 MB)
          </p>
        </button>
      ) : (
        <div className="space-y-3">
          <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-950">
            <img
              src={previewUrl}
              alt="Uploaded preview"
              className="max-h-80 w-full object-contain"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="truncate font-medium text-slate-700 dark:text-slate-200">
              {file?.name}
            </span>
            <div className="flex items-center gap-3">
              <span>{file ? formatFileSize(file.size) : ""}</span>
              <button
                type="button"
                onClick={() => inputRef.current?.click()}
                className="inline-flex items-center gap-1 font-medium text-emerald-600 hover:text-emerald-700 dark:text-emerald-400"
              >
                <ImagePlus className="h-3.5 w-3.5" />
                Replace
              </button>
            </div>
          </div>
        </div>
      )}

      {validationError && (
        <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
          {validationError}
        </p>
      )}
    </>
  );

  if (embedded) return content;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-5">
      {content}
    </div>
  );
}
