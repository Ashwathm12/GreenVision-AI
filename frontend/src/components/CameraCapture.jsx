import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Camera, CameraOff, Loader2, RefreshCw, SwitchCamera } from "lucide-react";

function mapCameraError(err) {
  const name = err?.name || "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Camera permission was denied. Please allow camera access in your browser settings and try again.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No camera device was found on this device.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Camera is currently in use by another application or tab. Close it and retry.";
  }
  if (name === "OverconstrainedError") {
    return "Requested camera mode is unavailable on this device.";
  }
  return err?.message || "Unable to access camera.";
}

export default function CameraCapture({ onCapture, loading }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const mountedRef = useRef(true);

  const [status, setStatus] = useState("idle"); // idle | starting | active | error
  const [facingMode, setFacingMode] = useState("environment");
  const [videoDevices, setVideoDevices] = useState([]);
  const [activeDeviceId, setActiveDeviceId] = useState("");
  const [activeLabel, setActiveLabel] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [switchNotice, setSwitchNotice] = useState("");
  const [capturing, setCapturing] = useState(false);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  const refreshDevices = useCallback(async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return [];
    const devices = await navigator.mediaDevices.enumerateDevices();
    const cams = devices.filter((d) => d.kind === "videoinput");
    if (mountedRef.current) {
      setVideoDevices(cams);
    }
    return cams;
  }, []);

  const startCamera = useCallback(
    async ({ targetFacing = facingMode, exactDeviceId = null } = {}) => {
      setErrorMessage("");
      setSwitchNotice("");

      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        setStatus("error");
        setErrorMessage(
          "Camera access requires a secure HTTPS connection on mobile (or localhost on desktop). Open this app over https://."
        );
        return null;
      }

      stopStream();
      setStatus("starting");

      const videoConstraints = exactDeviceId
        ? {
            deviceId: { exact: exactDeviceId },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          }
        : {
            facingMode: { ideal: targetFacing },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          };

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: videoConstraints,
        });

        if (!mountedRef.current) {
          stream.getTracks().forEach((t) => t.stop());
          return null;
        }

        streamRef.current = stream;
        const track = stream.getVideoTracks()[0];
        const settings = track?.getSettings?.() || {};
        const nextDeviceId = settings.deviceId || "";
        const detectedFacing = settings.facingMode || targetFacing;

        setActiveDeviceId(nextDeviceId);
        setActiveLabel(track?.label || (detectedFacing === "user" ? "Front Camera" : "Rear Camera"));
        setFacingMode(detectedFacing === "user" ? "user" : "environment");
        setStatus("active");

        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }

        await refreshDevices();
        return { deviceId: nextDeviceId, facingMode: detectedFacing };
      } catch (err) {
        if (!mountedRef.current) return null;
        setStatus("error");
        setErrorMessage(mapCameraError(err));
        return null;
      }
    },
    [facingMode, refreshDevices, stopStream]
  );

  useEffect(() => {
    mountedRef.current = true;
    startCamera({ targetFacing: "environment" });
    return () => {
      mountedRef.current = false;
      stopStream();
    };
    // Run once on mount; camera switches call startCamera explicitly
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSwitchCamera() {
    if (status === "starting") return;
    const prevDeviceId = activeDeviceId;
    const nextFacing = facingMode === "environment" ? "user" : "environment";

    const result = await startCamera({ targetFacing: nextFacing });
    if (!result) return;

    // On multi-camera devices where facingMode constraint picks the same lens/webcam,
    // cycle explicitly through enumerated videoinput deviceIds.
    if (result.deviceId && result.deviceId === prevDeviceId) {
      const cams = videoDevices.length > 0 ? videoDevices : await refreshDevices();
      if (cams.length > 1) {
        const idx = cams.findIndex((c) => c.deviceId === prevDeviceId);
        const nextCam = cams[(idx + 1) % cams.length];
        if (nextCam?.deviceId) {
          await startCamera({ exactDeviceId: nextCam.deviceId });
          return;
        }
      }
      setSwitchNotice("Only one camera was detected on this device.");
    }
  }

  function handleCapture() {
    const video = videoRef.current;
    if (!video || status !== "active" || video.videoWidth === 0 || video.videoHeight === 0) {
      return;
    }

    setCapturing(true);
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setCapturing(false);
      return;
    }

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        setCapturing(false);
        if (!blob) {
          setErrorMessage("Could not capture image frame from camera.");
          return;
        }
        const capturedFile = new File([blob], `green-vision-ai-cam-${Date.now()}.jpg`, {
          type: "image/jpeg",
        });
        onCapture(capturedFile);
      },
      "image/jpeg",
      0.92
    );
  }

  const isBusy = loading || capturing;

  return (
    <div className="space-y-3">
      <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-950 dark:border-slate-700">
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          className={`aspect-[4/3] w-full object-cover ${
            facingMode === "user" ? "-scale-x-100" : ""
          } ${status === "active" ? "block" : "hidden"}`}
        />

        {status === "active" && (
          <div className="pointer-events-none absolute inset-x-0 top-0 flex items-center justify-between bg-gradient-to-b from-black/60 to-transparent px-3 py-2 text-xs text-white">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-black/45 px-2.5 py-1 font-medium backdrop-blur-sm">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              {facingMode === "user" ? "Front" : "Rear"}
              {videoDevices.length > 1 ? ` (${videoDevices.length} cams)` : ""}
            </span>
            {activeLabel && (
              <span className="max-w-[55%] truncate text-[11px] text-slate-200">
                {activeLabel}
              </span>
            )}
          </div>
        )}

        {status === "starting" && (
          <div className="flex aspect-[4/3] flex-col items-center justify-center gap-2 px-4 text-center text-slate-300">
            <Loader2 className="h-7 w-7 animate-spin text-emerald-400" />
            <p className="text-sm font-medium">Starting camera...</p>
          </div>
        )}

        {status === "idle" && (
          <div className="flex aspect-[4/3] flex-col items-center justify-center gap-3 px-4 text-center text-slate-300">
            <CameraOff className="h-8 w-8 text-slate-500" />
            <p className="text-sm">Camera is paused</p>
            <button
              type="button"
              onClick={() => startCamera({ targetFacing: facingMode })}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-emerald-700"
            >
              <Camera className="h-4 w-4" />
              Start Camera
            </button>
          </div>
        )}

        {status === "error" && (
          <div className="flex aspect-[4/3] flex-col items-center justify-center gap-3 px-5 text-center">
            <AlertTriangle className="h-8 w-8 text-amber-400" />
            <p className="max-w-sm text-xs leading-relaxed text-slate-200">{errorMessage}</p>
            <button
              type="button"
              onClick={() => startCamera({ targetFacing: facingMode })}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Camera
            </button>
          </div>
        )}
      </div>

      {switchNotice && (
        <p className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
          {switchNotice}
        </p>
      )}

      <div className="grid grid-cols-2 gap-2.5">
        <button
          type="button"
          onClick={handleSwitchCamera}
          disabled={status === "starting"}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <SwitchCamera className="h-4 w-4" />
          Switch Camera
        </button>

        <button
          type="button"
          onClick={handleCapture}
          disabled={status !== "active" || isBusy}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-3 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isBusy ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Detecting...
            </>
          ) : (
            <>
              <Camera className="h-4 w-4" />
              Capture &amp; Detect
            </>
          )}
        </button>
      </div>
    </div>
  );
}
