import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  CalendarDays,
  Camera,
  ChevronDown,
  Home,
  Leaf,
  LogOut,
  MessageSquare,
  Moon,
  ShieldCheck,
  Sparkles,
  Sprout,
  Sun,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { comparePests, predictPest } from "./api/client";
import CameraCapture from "./components/CameraCapture";
import CompareView from "./components/CompareView";
import ControlsPanel from "./components/ControlsPanel";
import ImageUpload from "./components/ImageUpload";
import ResultsPanel from "./components/ResultsPanel";
import AccountGate from "./components/AccountGate";
import cropInspectionImage from "./assets/crop-inspection.svg";

export default function App() {
  const [session, setSession] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("lumipest-session") || "null");
    } catch {
      return null;
    }
  });
  const [activePage, setActivePage] = useState("Home");
  const [darkMode, setDarkMode] = useState(() => {
    const stored = localStorage.getItem("lumipest-theme");
    if (stored) return stored === "dark";
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
  });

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
  const [historyPeriod, setHistoryPeriod] = useState("week");
  const [historyRows, setHistoryRows] = useState([]);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [feedbackState, setFeedbackState] = useState("");
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const apiBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") ||
    "/api";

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
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  useEffect(() => {
    if (activePage !== "Results" || !session?.token) return;
    let alive = true;
    setHistoryBusy(true);
    fetch(
      `${apiBase}/history?period=${historyPeriod}&tz_offset=${
        new Date().getTimezoneOffset()
      }`,
      {
        headers: { Authorization: `Bearer ${session.token}` },
      },
    )
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "Could not load scan history.");
        }
        return data;
      })
      .then((data) => {
        if (alive) {
          setHistoryRows(data.scans || []);
          setHistoryError("");
        }
      })
      .catch((err) => {
        if (alive) setHistoryError(err.message);
      })
      .finally(() => {
        if (alive) setHistoryBusy(false);
      });
    return () => {
      alive = false;
    };
  }, [activePage, historyPeriod, session?.token]);

  useEffect(() => {
    if (!session?.token) return;
    fetch(
      `${
        import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api"
      }/auth/me`,
      { headers: { Authorization: `Bearer ${session.token}` } },
    )
      .then((r) => {
        if (!r.ok) throw new Error();
        return r.json();
      })
      .then((data) =>
        setSession((current) =>
          current ? { ...current, user: data.user } : current
        )
      )
      .catch(() => {
        localStorage.removeItem("lumipest-session");
        setSession(null);
      });
  }, []);

  function acceptSession(data) {
    localStorage.setItem("lumipest-session", JSON.stringify(data));
    setSession(data);
  }

  if (!session?.token) return <AccountGate onSignedIn={acceptSession} />;

  const navItems = [
    { name: "Home", icon: Home },
    { name: "Detector", icon: Activity },
    { name: "Product", icon: Sprout },
    { name: "Results", icon: BarChart3 },
    { name: "Contact", icon: MessageSquare },
  ];
  function signOut() {
    localStorage.removeItem("lumipest-session");
    setSession(null);
  }

  async function saveScanHistory(targetFile, scanResult) {
    const imageBase64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.onerror = reject;
      reader.readAsDataURL(targetFile);
    });
    const response = await fetch(`${apiBase}/history`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.token}`,
      },
      body: JSON.stringify({
        filename: targetFile.name || "camera-capture.jpg",
        image_base64: imageBase64,
        result: scanResult,
      }),
    });
    if (!response.ok) {
      throw new Error(
        "The result was created, but the scan could not be saved to history.",
      );
    }
  }

  async function removeHistoryItem(id) {
    const response = await fetch(`${apiBase}/history/${id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${session.token}` },
    });
    if (response.ok) {
      setHistoryRows((rows) => rows.filter((row) => row.id !== id));
    }
  }

  function renderInfoPage() {
    if (activePage === "Home") {
      return (
        <>
          <div className="welcome-banner">
            <div>
              <span className="eyebrow">
                <Sparkles size={14} /> YOUR FIELD WORKSPACE
              </span>
              <h1>Good to see you, {session.user?.username || "there"}.</h1>
              <p>
                Green Vision AI explores how computer vision can help people identify
                visible crop pests and review field images with more context.
              </p>
              <button
                className="home-cta"
                onClick={() => setActivePage("Detector")}
              >
                Open pest detector <Activity size={16} />
              </button>
            </div>
            <div className="welcome-visual">
              <img className="welcome-photo" src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=900&q=85" alt="Sunlit rows of healthy crops" />
              <div className="visual-orbit orbit-one" />
              <div className="visual-orbit orbit-two" />
              <div className="visual-leaf">
                <Leaf size={76} />
              </div>
              <span className="visual-tag">FIELD READY</span>
            </div>
          </div>
          <div className="section-heading">
            <div>
              <span className="eyebrow">OVERVIEW</span>
              <h2>A practical tool for crop health</h2>
            </div>
            <span className="muted-caption">
              Why we built Green Vision AI
            </span>
          </div>
          <div className="feature-grid">
            <article className="feature-card">
              <img className="feature-photo project-photo" src={cropInspectionImage} alt="Illustration of crop rows and an insect being inspected" />
              <span className="feature-icon green">
                <Activity />
              </span>
              <span className="feature-index">01 / DETECT</span>
              <h3>The project</h3>
              <p>
                Agricultural pests can damage crops and reduce yield. Green Vision AI
                is a computer vision project that analyzes crop photos to
                identify visible pest candidates and make image review faster
                and more accessible.
              </p>
            </article>
            <article className="feature-card">
              <img className="feature-photo" src="https://images.unsplash.com/photo-1464226184884-fa280b87c399?auto=format&fit=crop&w=720&q=80" alt="Fresh produce growing in a field" />
              <span className="feature-icon gold">
                <Sparkles />
              </span>
              <span className="feature-index">02 / UNDERSTAND</span>
              <h3>What we are trying to do</h3>
              <p>
                We are exploring pest detection across real-world image
                conditions, including changes in brightness. The goal is to give
                growers and students a useful starting point for inspecting crop
                health.
              </p>
            </article>
            <article className="feature-card">
              <img className="feature-photo" src="https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=720&q=80" alt="Agricultural field ready for inspection" />
              <span className="feature-icon blue">
                <ShieldCheck />
              </span>
              <span className="feature-index">03 / REVIEW</span>
              <h3>How it can help</h3>
              <p>
                A quick visual scan can help users prioritize where to look more
                closely, keep a record of observations, and understand the
                model's suggestions. Every result remains reviewable against the
                original image.
              </p>
            </article>
          </div>
          <section className="home-story-section">
            <div className="home-story-copy">
              <span className="eyebrow"><Leaf size={14} /> WHY PEST MONITORING MATTERS</span>
              <h2>Small signs in a field can make a big difference.</h2>
              <p>From leafy vegetables to fruit and grain crops, plants face many kinds of pests. Beetles, aphids, caterpillars, and other insects can hide under leaves or blend into busy backgrounds. A quick walk through a field can miss early signs, especially when there are many plants to check.</p>
              <p>Green Vision AI helps turn a crop photo into a focused place to start looking. It highlights possible pest locations, names the model's candidate classes, and shows confidence scores so a person can inspect the image more closely.</p>
              <p>Think of each result as a visual aid: lighting, camera focus, crop variety, and the model's training data all affect what it can recognize. Your own observation remains an important part of deciding what to do next.</p>
              <div className="pest-chips"><span>Beetles</span><span>Aphids</span><span>Caterpillars</span><span>Leaf pests</span></div>
            </div>
            <figure className="home-story-image"><img src={cropInspectionImage} alt="Crop rows with a beetle highlighted for closer inspection" /><figcaption>Illustration: a photo helps direct attention to a possible pest.</figcaption></figure>
          </section>
          <section className="journey-card">
            <div><span className="eyebrow">A SIMPLE REVIEW FLOW</span><h2>From field photo to informed follow-up</h2><p>Each step makes the model's suggestion easier to understand and verify.</p></div>
            <div className="journey-steps"><div><span><b>01</b><i style={{ width: "34%" }} /></span><strong>Capture</strong><small>Choose a clear crop image</small></div><div><span><b>02</b><i style={{ width: "67%" }} /></span><strong>Review</strong><small>Inspect boxes and scores</small></div><div><span><b>03</b><i style={{ width: "100%" }} /></span><strong>Follow up</strong><small>Save useful observations</small></div></div>
          </section>
          <div className="home-lower">
            <div className="lower-card">
              <span className="eyebrow">GETTING STARTED</span>
              <h3>What you can do here</h3>
              <div className="steps-row">
                <span>
                  <b>1</b> Analyze a crop image
                </span>
                <span>
                  <b>2</b> Review boxes and scores
                </span>
                <span>
                  <b>3</b> Track scans over time
                </span>
              </div>
            </div>
            <div className="lower-card accent-card">
              <span className="eyebrow">OUR AIM</span>
              <h3>Support careful crop monitoring</h3>
              <p>
                Green Vision AI is a learning and decision-support project. We want to
                make image-based pest inspection more understandable, while
                keeping human observation at the center.
              </p>
            </div>
          </div>
        </>
      );
    }
    if (activePage === "Product") {
      return (
        <>
          <span className="eyebrow">THE PLATFORM</span>
          <h1 className="page-title">Product</h1>
          <p className="page-lead">
            A practical image analysis workspace for agricultural pest
            monitoring.
          </p>
          <div className="product-hero">
            <div>
              <span className="eyebrow">GREEN VISION AI DETECTION WORKFLOW</span>
              <h2>
                Computer vision<br />for crop inspection.
              </h2>
              <p>
                Green Vision AI combines object detection models, image preparation,
                confidence scoring, and brightness estimation to support
                agricultural pest image review.
              </p>
              <button
                className="home-cta"
                onClick={() => setActivePage("Detector")}
              >
                Try the detector <Activity size={16} />
              </button>
            </div>
            <div className="product-graphic">
              <img className="product-photo" src="https://images.unsplash.com/photo-1518977676601-b53f82aba655?auto=format&fit=crop&w=700&q=85" alt="Macro view of a small insect on a leaf" />
              <div className="scan-frame">
                <Leaf size={62} />
                <i />
                <i />
                <i />
                <i />
              </div>
              <span>IMAGE ANALYSIS</span>
            </div>
          </div>
          <div className="feature-grid product-grid">
            <article className="feature-card">
              <img className="feature-photo" src="https://images.unsplash.com/photo-1518977676601-b53f82aba655?auto=format&fit=crop&w=720&q=80" alt="Insect among crop leaves" />
              <h3>YOLO object detection</h3>
              <p>
                The project can load a beetle-focused YOLOv8 checkpoint and
                broader YOLO11 pest checkpoints. Baseline and GAN slots can use
                locally trained weights or the configured IP102 fallback.
              </p>
            </article>
            <article className="feature-card">
              <img className="feature-photo" src="https://images.unsplash.com/photo-1518531933037-91b2f5f229cc?auto=format&fit=crop&w=720&q=80" alt="Leaf texture under natural light" />
              <h3>Image processing</h3>
              <p>
                Images are orientation-corrected, converted to RGB, and resized
                for inference. Overlapping suggestions from active models are
                merged to reduce duplicate boxes.
              </p>
            </article>
            <article className="feature-card">
              <img className="feature-photo" src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=720&q=80" alt="Field rows viewed from above" />
              <h3>Brightness and outputs</h3>
              <p>
                A grayscale brightness estimate gives low, normal, or high
                lighting context. Results include class labels, bounding boxes,
                confidence scores, count, and inference time.
              </p>
            </article>
          </div>
          <section className="product-detail-section">
            <div className="product-detail-copy"><span className="eyebrow">WHAT YOU GET BACK</span><h2>Suggestions you can inspect, not just a label.</h2><p>After a scan, the annotated image brings candidate locations forward. The results panel pairs that view with class names, confidence scores, lighting context, and processing details.</p><p>That context can help you compare observations over time and decide which parts of a field image deserve a closer look. Green Vision AI is designed to support review; it does not replace field expertise or confirm that a crop is healthy.</p><div className="product-stat-row"><div><strong>102</strong><span>categories in the configured broad fallback</span></div><div><strong>3</strong><span>lighting labels: low, normal, high</span></div><div><strong>4</strong><span>useful output details shown per scan</span></div></div></div>
            <div className="sample-output-card"><div className="sample-output-top"><span>ILLUSTRATIVE SCAN OUTPUT</span><span className="sample-pill">Example</span></div><div className="sample-output-image"><img src={cropInspectionImage} alt="Illustrative annotated crop image"/><span className="sample-box"><b>Possible pest</b><small>Review candidate</small></span></div><div className="sample-output-metrics"><span><i className="sample-dot green-dot"/>Location highlighted</span><span><i className="sample-dot gold-dot"/>Confidence for review</span></div><small className="sample-note">Illustration only. Actual detections depend on the selected model and image.</small></div>
          </section>
          <section className="product-flow-panel"><div><span className="eyebrow">THE ANALYSIS PATH</span><h2>Four clear stages behind a scan</h2><p>Each stage adds context that helps make the final result easier to review.</p></div><div className="flow-bars"><div><span>Prepare image</span><i><b style={{ width: "30%" }}/></i></div><div><span>Find candidates</span><i><b style={{ width: "54%" }}/></i></div><div><span>Score and classify</span><i><b style={{ width: "76%" }}/></i></div><div><span>Review annotated output</span><i><b style={{ width: "100%" }}/></i></div></div></section>
          <div className="section-heading product-section-heading">
            <div>
              <span className="eyebrow">MODELS AND METHODS</span>
              <h2>What powers the analysis</h2>
            </div>
          </div>
          <div className="feature-grid">
            <article className="feature-card">
              <span className="feature-index">SPECIALIST MODEL</span>
              <h3>Beetle and larva detector</h3>
              <p>
                The configured YOLOv8 checkpoint is a single-class beetle
                detector. The ensemble runs it at higher image size to improve
                small-object recall.
              </p>
            </article>
            <article className="feature-card">
              <span className="feature-index">GENERAL MODEL</span>
              <h3>IP102 agricultural pests</h3>
              <p>
                The configured YOLO11 checkpoint covers 102 pest categories.
                Baseline and GAN use this fallback when project-trained weights
                are not installed.
              </p>
            </article>
            <article className="feature-card">
              <span className="feature-index">POST-PROCESSING</span>
              <h3>Confidence and box merging</h3>
              <p>
                Confidence filtering applies the selected threshold. IoU-based
                suppression merges duplicate boxes from distinct models.
                Lighting context uses mean grayscale brightness.
              </p>
            </article>
          </div>
        </>
      );
    }
    if (activePage === "Results") {
      const rangeDays = historyPeriod === "day" ? 1 : historyPeriod === "month" ? 30 : 7;
      const usageBuckets = Array.from({ length: rangeDays }, (_, index) => {
        const date = new Date();
        date.setHours(0, 0, 0, 0);
        date.setDate(date.getDate() - (rangeDays - index - 1));
        const key = `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
        const scans = historyRows.filter((scan) => {
          const scannedAt = new Date(scan.created_at);
          return `${scannedAt.getFullYear()}-${scannedAt.getMonth()}-${scannedAt.getDate()}` === key;
        }).length;
        return { date, scans };
      });
      const activeDays = usageBuckets.filter((day) => day.scans > 0).length;
      const totalScans = usageBuckets.reduce((sum, day) => sum + day.scans, 0);
      const maxScans = Math.max(1, ...usageBuckets.map((day) => day.scans));
      const modelUsage = historyRows.reduce((usage, scan) => {
        const scanResult = scan.result || {};
        const names = scanResult.models_used?.length
          ? scanResult.models_used
          : scanResult.baseline || scanResult.gan
          ? [scanResult.baseline?.model_label || "Baseline", scanResult.gan?.model_label || "GAN"].filter(Boolean)
          : [scanResult.model_label || scanResult.model || "Model not recorded"];
        for (const name of new Set(names)) usage[name] = (usage[name] || 0) + 1;
        return usage;
      }, {});
      return (
        <>
          <span className="eyebrow">YOUR SCAN DATABASE</span>
          <h1 className="page-title">Results history</h1>
          <p className="page-lead">
            Review uploaded images, model findings, and scan details across your
            recent activity.
          </p>
          <div className="history-toolbar">
            <div>
              <CalendarDays size={17} />
              <strong>Time range</strong>
            </div>
            <div className="period-tabs">
              {[["day", "Today"], ["week", "This week"], [
                "month",
                "This month",
              ]].map(([key, label]) => (
                <button
                  key={key}
                  className={historyPeriod === key ? "selected" : ""}
                  onClick={() => setHistoryPeriod(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          <section className="usage-panel" aria-label="Scan activity chart">
            <div className="usage-heading">
              <div><span className="eyebrow">YOUR ACTIVITY</span><h2>Field work at a glance</h2><p>See which days you used Green Vision AI in this time range.</p></div>
              <div className="usage-totals"><strong>{totalScans}</strong><span>scans</span><strong>{activeDays}</strong><span>active days</span></div>
            </div>
            <div className={`usage-chart ${historyPeriod === "day" ? "single-day" : ""}`} role="img" aria-label={`${totalScans} scans across ${activeDays} active days`}>
              {usageBuckets.map(({ date, scans }) => (
                <div className="usage-day" key={date.toISOString()} title={`${date.toLocaleDateString()}: ${scans} scans`}>
                  <span className="usage-count">{scans || ""}</span>
                  <div className="usage-track"><i style={{ height: `${scans ? Math.max(12, (scans / maxScans) * 100) : 4}%` }} /></div>
                  <span className="usage-label">{historyPeriod === "month" ? date.toLocaleDateString(undefined, { day: "numeric" }) : date.toLocaleDateString(undefined, { weekday: "short" })}</span>
                </div>
              ))}
            </div>
            {Object.keys(modelUsage).length > 0 && <div className="usage-models"><strong>Models used</strong>{Object.entries(modelUsage).map(([name, count]) => <span key={name}>{name}<b>{count} {count === 1 ? "scan" : "scans"}</b></span>)}</div>}
            {!totalScans && <p className="usage-empty">Your scan activity will appear here after your first analysis.</p>}
          </section>
          {historyError && (
            <p className="form-message form-error">{historyError}</p>
          )}
          {historyBusy
            ? <div className="history-empty">Loading your scan history...</div>
            : historyRows.length === 0
            ? (
              <div className="history-empty">
                <BarChart3 size={30} />
                <h3>No scans in this period</h3>
                <p>
                  Run an analysis in Detector and it will appear here with the
                  original image and model findings.
                </p>
                <button
                  className="home-cta"
                  onClick={() => setActivePage("Detector")}
                >
                  Open detector <Activity size={15} />
                </button>
              </div>
            )
            : (
              <div className="history-list">
                {historyRows.map((scan) => {
                  const detections = scan.result?.detections ||
                    [
                      ...(scan.result?.baseline?.detections || []),
                      ...(scan.result?.gan?.detections || []),
                    ];
                  return (
                    <article className="history-card" key={scan.id}>
                      <img
                        src={`data:image/jpeg;base64,${scan.image_thumb}`}
                        alt="Uploaded crop scan"
                      />
                      <div className="history-details">
                        <div className="history-date">
                          {new Date(scan.created_at).toLocaleString()}
                        </div>
                        <h3>{scan.filename}</h3>
                        <p>
                          {scan.result?.model_label ||
                            "Baseline vs GAN comparison"} |{" "}
                          {scan.result?.lighting_label ||
                            scan.result?.baseline?.lighting_label || "Unknown"}
                          {" "}
                          lighting | {scan.result?.inference_ms ??
                            scan.result?.baseline?.inference_ms ??
                            "not available"} ms
                          {scan.result?.mean_brightness != null &&
                            ` | brightness ${scan.result.mean_brightness}/255`}
                        </p>
                        {scan.result?.models_used?.length > 0 && (
                          <p>Models: {scan.result.models_used.join(", ")}</p>
                        )}
                        <div className="history-findings">
                          <strong>
                            {detections.length} candidate detections
                          </strong>
                        </div>
                        {detections.length > 0 && (
                          <details className="history-detections">
                            <summary>View all detection details</summary>
                            <div>
                              {detections.map((d, i) => (
                                <p key={`${d.class_name}-${i}`}>
                                  <strong>{i + 1}. {d.class_name}</strong>
                                  <span>
                                    {(d.confidence * 100).toFixed(1)}%
                                    confidence
                                  </span>
                                  <small>
                                    Box: {d.box?.map((value) =>
                                      Number(value).toFixed(0)
                                    ).join(", ") || "not available"}
                                  </small>
                                </p>
                              ))}
                            </div>
                          </details>
                        )}
                      </div>
                      <button
                        className="history-delete"
                        onClick={() => removeHistoryItem(scan.id)}
                        title="Delete history item"
                        aria-label="Delete history item"
                      >
                        <Trash2 size={16} />
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
        </>
      );
    }
    return (
      <>
        <span className="eyebrow">PROJECT SUPPORT</span>
        <h1 className="page-title">Contact us</h1>
        <p className="page-lead">
          Report a bug, share feedback, or ask a question about Green Vision AI.
        </p>
        <div className="contact-layout">
          <div className="contact-note">
            <span className="feature-icon green">
              <MessageSquare size={18} />
            </span>
            <h2>Help us improve Green Vision AI</h2>
            <p>
              Your feedback helps us improve the workflow, explain model
              behavior, and make the project more useful for crop image review.
            </p>
            <div className="contact-prompt">
              <strong>Helpful bug reports include</strong>
              <span>What you were trying to do</span>
              <span>What you expected</span>
              <span>What happened instead</span>
            </div>
            <small>Messages are saved for the project team to review.</small>
          </div>
          <form
            className="contact-form"
            onSubmit={async (event) => {
              event.preventDefault();
              setFeedbackState("Sending...");
              const formElement = event.currentTarget;
              const form = new FormData(formElement);
              try {
                const response = await fetch(`${apiBase}/feedback`, {
                  method: "POST",
                  headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${session.token}`,
                  },
                  body: JSON.stringify({
                    category: form.get("category"),
                    subject: form.get("subject"),
                    message: form.get("message"),
                  }),
                });
                const data = await response.json();
                if (!response.ok) {
                  throw new Error(
                    data.detail || "Could not send your message.",
                  );
                }
                setFeedbackState(data.message);
                formElement.reset();
              } catch (err) {
                setFeedbackState(err.message);
              }
            }}
          >
            <label>
              Message type<select name="category">
                <option value="feedback">Product feedback</option>
                <option value="bug">Report a bug</option>
                <option value="question">Ask a question</option>
              </select>
            </label>
            <label>
              Subject<input
                name="subject"
                required
                minLength="3"
                maxLength="120"
                placeholder="Briefly describe your message"
              />
            </label>
            <label>
              Details<textarea
                name="message"
                required
                minLength="10"
                maxLength="4000"
                rows="7"
                placeholder="Tell us what happened or what you would like to see..."
              />
            </label>
            {feedbackState && (
              <p className="form-message form-success">{feedbackState}</p>
            )}
            <button className="auth-submit">
              Send message <MessageSquare size={15} />
            </button>
          </form>
        </div>
      </>
    );
  }

  function handleFileSelect(nextFile) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(nextFile);
    setPreviewUrl(URL.createObjectURL(nextFile));
    setResult(null);
    setCompareResult(null);
    setError("");
    void runInferenceForFile(nextFile, compareMode);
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
        await saveScanHistory(targetFile, response);
      } else {
        const response = await predictPest({
          file: targetFile,
          model: "ensemble",
          conf: confidence,
        });
        setResult(response);
        await saveScanHistory(targetFile, response);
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
    <div className="workspace min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <aside className="sidebar">
        <a className="sidebar-brand" onClick={() => setActivePage("Home")}>
          <span className="brand-mark">
            <BugIcon />
          </span>
          <span>
            Green Vision AI<small>FIELD INTELLIGENCE</small>
          </span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav">
          {navItems.map(({ name, icon: Icon }) => (
            <button
              key={name}
              className={activePage === name ? "active" : ""}
              onClick={() => setActivePage(name)}
            >
              <Icon size={18} />
              {name}
              {activePage === name && <i />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-status">
            <span />
            <div>
              <strong>Detection system</strong>
              <small>Ready for analysis</small>
            </div>
          </div>
          <div className="user-row">
            <div className="user-avatar">
              {session.user?.username?.[0]?.toUpperCase() || "U"}
            </div>
            <div className="user-meta">
              <strong>{session.user?.username}</strong>
              <small>Workspace member</small>
            </div>
            <button
              className="logout-button"
              onClick={signOut}
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="workspace-top">
          <div>
            <span className="top-crumb">
              GREEN VISION AI <span>/</span> {activePage.toUpperCase()}
            </span>
            <span className="top-greeting">Hi, {session.user?.username}</span>
          </div>
          <div className="top-actions">
            {activePage === "Detector" && (
              <div className="detector-mode">
                <button
                  className={!compareMode ? "selected" : ""}
                  onClick={() => handleToggleCompareMode(false)}
                >
                  Single
                </button>
                <button
                  className={compareMode ? "selected" : ""}
                  onClick={() => handleToggleCompareMode(true)}
                >
                  Compare
                </button>
              </div>
            )}
            <span className="system-pill">
              <i /> System ready
            </span>
            <button
              type="button"
              className="theme-toggle"
              onClick={() => setDarkMode((prev) => !prev)}
              aria-label={darkMode
                ? "Switch to light mode"
                : "Switch to dark mode"}
            >
              {darkMode ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <button className="top-user" aria-haspopup="menu" aria-expanded={accountMenuOpen} onClick={() => setAccountMenuOpen((open) => !open)}>
              <span className="user-avatar small">
                {session.user?.username?.[0]?.toUpperCase() || "U"}
              </span>
              {session.user?.username}
              <ChevronDown size={15} />
            </button>
            {accountMenuOpen && <div className="account-menu" role="menu"><strong>{session.user?.username}</strong><span>{session.user?.email || "Workspace member"}</span><button role="menuitem" onClick={() => { setAccountMenuOpen(false); signOut(); }}><LogOut size={15} /> Sign out</button></div>}
          </div>
        </header>
        <main className="workspace-content">
          {activePage === "Detector"
            ? (
              <>
                <div className="detector-intro">
                  <span className="eyebrow">IMAGE ANALYSIS</span>
                  <h1>Pest detector</h1>
                  <p>
                    Upload or capture a crop image to find and review candidate
                    pests.
                  </p>
                </div>
                <div className="mx-auto max-w-6xl px-0 py-5 sm:px-2">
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

                        {inputMode === "upload"
                          ? (
                            <ImageUpload
                              embedded
                              file={file}
                              previewUrl={previewUrl}
                              onFileSelect={handleFileSelect}
                              onClear={handleClear}
                            />
                          )
                          : (
                            <CameraCapture
                              onCapture={handleCameraCapture}
                              loading={loading}
                            />
                          )}
                      </div>

                      <ControlsPanel
                        confidence={confidence}
                        onConfidenceChange={setConfidence}
                        onRunDetection={() =>
                          runInferenceForFile(file, compareMode)}
                        canRun={Boolean(file)}
                        loading={loading}
                        compareMode={compareMode}
                      />
                    </section>

                    <section className="lg:col-span-7">
                      {compareMode
                        ? (
                          <CompareView
                            result={compareResult}
                            loading={loading}
                            error={error}
                          />
                        )
                        : (
                          <ResultsPanel
                            result={result}
                            loading={loading}
                            error={error}
                          />
                        )}
                    </section>
                  </div>
                </div>
              </>
            )
            : renderInfoPage()}
        </main>
        <footer className="workspace-footer">
          Green Vision AI · Illumination-aware agricultural pest detection{" "}
          <span>
            Use model outputs as decision support and verify findings in the
            field.
          </span>
        </footer>
      </div>
    </div>
  );
}

function BugIcon() {
  return <Leaf size={20} />;
}
