import { useEffect, useMemo, useState } from "react";
import {
  fetchConfig,
  fetchHistory,
  fetchReport,
  fetchSamples,
  runInspection,
  uploadImage,
  type AppConfig,
  type Inspection,
  type Sample,
  type UploadRecord,
} from "./api";

type LoadedImage = {
  kind: "sample" | "upload";
  id: string;
  title: string;
  imageUrl: string;
  width: number;
  height: number;
  detail: string;
};

type View = "inspect" | "compare" | "history" | "report" | "evaluation";

type EvalRow = {
  id: string;
  title: string;
  family: string;
  split: string;
  expected_disposition: string | null;
  predicted_disposition: string;
  defect_percent: number;
  categories: string[];
  finding_count: number;
  iou: number | null;
  failure: boolean;
  image_url: string;
};

type Evaluation = {
  coupon: Record<string, number | null>;
  dagm_holdout: Record<string, number | null>;
  rows: EvalRow[];
  notes: string[];
  experimental_label: string;
};

function LearnedPanel() {
  const [comparison, setComparison] = useState<Record<string, unknown> | null>(null);
  useEffect(() => {
    void fetch("/api/learned-comparison")
      .then((response) => response.json())
      .then(setComparison)
      .catch(() => setComparison(null));
  }, []);
  if (!comparison) return null;
  const classical = comparison.classical as { accuracy?: number; f1?: number; mean_defect_iou?: number } | undefined;
  const learned = comparison.learned as { accuracy?: number; f1?: number } | undefined;
  return (
    <div className="learned">
      <h3>Learned-model comparison</h3>
      <p>{String(comparison.decision ?? comparison.reason ?? "")}</p>
      {classical && learned ? (
        <p>
          Full held-out DAGM Class 1 Test split · classical accuracy {classical.accuracy} / F1 {classical.f1} / IoU{" "}
          {classical.mean_defect_iou} · learned accuracy {learned.accuracy} / F1 {learned.f1}
        </p>
      ) : null}
      <p>Shipped system: {String(comparison.shipped_system ?? "classical")}</p>
    </div>
  );
}

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [loaded, setLoaded] = useState<LoadedImage | null>(null);
  const [referenceId, setReferenceId] = useState("coupon-good-ref");
  const [inspection, setInspection] = useState<Inspection | null>(null);
  const [compareLeft, setCompareLeft] = useState<Inspection | null>(null);
  const [compareRight, setCompareRight] = useState<Inspection | null>(null);
  const [showOverlay, setShowOverlay] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [view, setView] = useState<View>("inspect");
  const [darkThreshold, setDarkThreshold] = useState(16);
  const [history, setHistory] = useState<Inspection[]>([]);
  const [report, setReport] = useState<Inspection | null>(null);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);

  useEffect(() => {
    Promise.all([fetchConfig(), fetchSamples()])
      .then(([nextConfig, nextSamples]) => {
        setConfig(nextConfig);
        setSamples(nextSamples);
        if (nextConfig.default_params?.dark_residual_threshold) {
          setDarkThreshold(nextConfig.default_params.dark_residual_threshold);
        }
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const limitLabel = useMemo(() => {
    if (!config) return "JPEG, PNG, WebP, or BMP";
    const mib = Math.round(config.max_upload_bytes / (1024 * 1024));
    return `${config.allowed_extensions.join(", ")} · max ${mib} MiB · max edge ${config.max_image_edge}px`;
  }, [config]);

  const references = samples.filter((sample) => sample.role === "reference" || sample.role === "acceptable");

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError(null);
    setInspection(null);
    try {
      const record: UploadRecord = await uploadImage(file);
      setLoaded({
        kind: "upload",
        id: record.id,
        title: record.original_name,
        imageUrl: record.image_url,
        width: record.width,
        height: record.height,
        detail: `${record.content_type} · ${(record.byte_size / 1024).toFixed(1)} KiB`,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  function loadSample(sample: Sample) {
    setError(null);
    setInspection(null);
    setLoaded({
      kind: "sample",
      id: sample.id,
      title: sample.title,
      imageUrl: sample.image_url,
      width: sample.width ?? 0,
      height: sample.height ?? 0,
      detail: `${sample.family} · ${sample.role} · ${sample.license ?? "see docs"}`,
    });
  }

  async function inspectLoaded() {
    if (!loaded) return;
    setBusy(true);
    setError(null);
    try {
      const result = await runInspection(loaded.kind, loaded.id, {
        referenceKind: referenceId ? "sample" : undefined,
        referenceId: referenceId || undefined,
        params: { dark_residual_threshold: darkThreshold },
      });
      setInspection(result);
      setShowOverlay(true);
      setHistory(await fetchHistory());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Inspection failed.");
    } finally {
      setBusy(false);
    }
  }

  async function runCompare() {
    setBusy(true);
    setError(null);
    try {
      const [left, right] = await Promise.all([
        runInspection("sample", "coupon-good", { referenceKind: "sample", referenceId: "coupon-good-ref" }),
        runInspection("sample", "coupon-scratch", { referenceKind: "sample", referenceId: "coupon-good-ref" }),
      ]);
      setCompareLeft(left);
      setCompareRight(right);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setBusy(false);
    }
  }

  const displayUrl = inspection && showOverlay ? inspection.overlay_url : loaded?.imageUrl;

  return (
    <div className="bench">
      <header className="topbar">
        <div>
          <p className="eyebrow">Project 9 · experimental prototype</p>
          <h1>Coupon Inspection Bench</h1>
        </div>
        <p className="banner" role="status">
          {config?.experimental_label ??
            "Experimental detection. This prototype is not a production inspection system."}
        </p>
      </header>

      <nav className="views">
        <button type="button" className={view === "inspect" ? "is-active" : ""} onClick={() => setView("inspect")}>
          Inspect
        </button>
        <button type="button" className={view === "compare" ? "is-active" : ""} onClick={() => setView("compare")}>
          Compare
        </button>
        <button
          type="button"
          className={view === "history" ? "is-active" : ""}
          onClick={() => {
            setView("history");
            void fetchHistory().then(setHistory).catch((err: Error) => setError(err.message));
          }}
        >
          History
        </button>
        <button type="button" className={view === "report" ? "is-active" : ""} onClick={() => setView("report")}>
          Report
        </button>
        <button
          type="button"
          className={view === "evaluation" ? "is-active" : ""}
          onClick={() => {
            setView("evaluation");
            setBusy(true);
            void fetch("/api/evaluation/run", { method: "POST" })
              .then(async (response) => {
                if (!response.ok) throw new Error("Evaluation failed.");
                setEvaluation(await response.json());
              })
              .catch((err: Error) => setError(err.message))
              .finally(() => setBusy(false));
          }}
        >
          Evaluation
        </button>
      </nav>

      {view === "evaluation" ? (
        <section className="compare">
          <div className="stage-head">
            <h2>Sample-set evaluation</h2>
            <p>Held-out and demo images, including failures. {evaluation?.experimental_label}</p>
            {error ? <p className="error">{error}</p> : null}
            {evaluation ? (
              <p>
                Coupon pack accuracy {String(evaluation.coupon.accuracy)} · committed DAGM subset accuracy{" "}
                {String(evaluation.dagm_holdout.accuracy)} · committed DAGM mean IoU{" "}
                {String(evaluation.dagm_holdout.mean_defect_iou)}. The learned panel below uses the full held-out
                DAGM Class 1 Test split.
              </p>
            ) : (
              <p className="muted">{busy ? "Running evaluation…" : "Open this view to run the sample-set evaluation."}</p>
            )}
          </div>
            {evaluation ? (
            <>
              <LearnedPanel />
              <ul className="notes">
                {evaluation.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
              <table className="history">
                <thead>
                  <tr>
                    <th>Sample</th>
                    <th>Family</th>
                    <th>Expected</th>
                    <th>Predicted</th>
                    <th>Defect %</th>
                    <th>IoU</th>
                    <th>Failure</th>
                  </tr>
                </thead>
                <tbody>
                  {evaluation.rows.map((row) => (
                    <tr key={row.id} className={row.failure ? "fail-row" : ""}>
                      <td>{row.title}</td>
                      <td>{row.family}</td>
                      <td>{row.expected_disposition}</td>
                      <td>{row.predicted_disposition}</td>
                      <td>{row.defect_percent.toFixed(3)}</td>
                      <td>{row.iou === null ? "—" : row.iou.toFixed(3)}</td>
                      <td>{row.failure ? "yes" : "no"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : null}
        </section>
      ) : view === "history" ? (
        <section className="compare">
          <div className="stage-head">
            <h2>Inspection history</h2>
            <p>Stored results are the same records later opened as reports.</p>
            {error ? <p className="error">{error}</p> : null}
          </div>
          {history.length === 0 ? (
            <p className="muted pad">No inspections have been stored yet.</p>
          ) : (
            <table className="history">
              <thead>
                <tr>
                  <th>Stored (UTC)</th>
                  <th>Source</th>
                  <th>Disposition</th>
                  <th>Defect %</th>
                  <th>Findings</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {history.map((item) => (
                  <tr key={item.id}>
                    <td>{item.created_at}</td>
                    <td>{item.source_name}</td>
                    <td className={`disp ${item.disposition}`}>{item.disposition}</td>
                    <td>{item.defect_percent.toFixed(4)}</td>
                    <td>{item.finding_count}</td>
                    <td>
                      <button
                        type="button"
                        onClick={() => {
                          void fetchReport(item.id)
                            .then((next) => {
                              setReport(next);
                              setView("report");
                            })
                            .catch((err: Error) => setError(err.message));
                        }}
                      >
                        Open report
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      ) : view === "report" ? (
        <section className="compare">
          <div className="stage-head">
            <h2>Inspection report</h2>
            <p>{config?.experimental_label}</p>
          </div>
          {report || inspection ? (
            <article className="report">
              {(() => {
                const item = report ?? inspection!;
                return (
                  <>
                    <p>
                      {item.source_name} · {item.created_at} · {item.disposition}
                    </p>
                    <p>
                      Defect percentage {item.defect_percent.toFixed(4)}% = 100 × {item.defect_area_px} /{" "}
                      {item.inspected_area_px} px
                    </p>
                    <img src={item.overlay_url} alt="Stored overlay" />
                    <ol className="findings">
                      {item.findings.map((finding) => (
                        <li key={`${finding.x}-${finding.y}-${finding.category}`}>
                          {finding.category} at ({finding.x}, {finding.y})
                        </li>
                      ))}
                    </ol>
                    <p>
                      <a href={`/api/inspections/${item.id}/report?format=html`} target="_blank" rel="noreferrer">
                        Open printable HTML report
                      </a>
                    </p>
                  </>
                );
              })()}
            </article>
          ) : (
            <p className="muted pad">Run an inspection or open a history row to generate a report.</p>
          )}
        </section>
      ) : view === "compare" ? (
        <section className="compare">
          <div className="stage-head">
            <h2>Acceptable vs defective</h2>
            <p>Both images are inspected against the accepted coupon reference.</p>
            <button className="primary inline" type="button" disabled={busy} onClick={() => void runCompare()}>
              Compare sample pair
            </button>
            {error ? <p className="error">{error}</p> : null}
          </div>
          <div className="compare-grid">
            {[compareLeft, compareRight].map((item, index) => (
              <article key={index} className="compare-card">
                {item ? (
                  <>
                    <img src={item.overlay_url} alt={item.source_name} />
                    <h3>{item.source_name}</h3>
                    <p>
                      {item.disposition} · {item.defect_percent.toFixed(3)}% defect area
                    </p>
                    <p>{item.findings.map((finding) => finding.category).join(", ") || "no findings"}</p>
                  </>
                ) : (
                  <p className="muted">Run the comparison to load overlays.</p>
                )}
              </article>
            ))}
          </div>
        </section>
      ) : (
        <main className="layout">
          <aside className="rail">
            <section>
              <h2>Load an image</h2>
              <label
                className={`dropzone ${dragOver ? "is-over" : ""}`}
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(event) => {
                  event.preventDefault();
                  setDragOver(false);
                  void onFile(event.dataTransfer.files[0]);
                }}
              >
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.bmp,image/jpeg,image/png,image/webp,image/bmp"
                  onChange={(event) => void onFile(event.target.files?.[0])}
                />
                <strong>{busy ? "Working…" : "Drop or choose a product image"}</strong>
                <span>{limitLabel}</span>
              </label>
              <label className="field">
                Accepted reference
                <select value={referenceId} onChange={(event) => setReferenceId(event.target.value)}>
                  <option value="">No reference</option>
                  {references.map((sample) => (
                    <option key={sample.id} value={sample.id}>
                      {sample.title}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                Dark residual threshold ({darkThreshold})
                <input
                  type="range"
                  min={8}
                  max={40}
                  value={darkThreshold}
                  onChange={(event) => setDarkThreshold(Number(event.target.value))}
                />
              </label>
              {error ? <p className="error">{error}</p> : null}
              <button className="primary" type="button" disabled={!loaded || busy} onClick={() => void inspectLoaded()}>
                Run classical inspection
              </button>
            </section>

            <section>
              <h2>Sample tray</h2>
              {samples.length === 0 ? (
                <p className="muted">No sample images are available yet.</p>
              ) : (
                <ul className="tray">
                  {samples.map((sample) => (
                    <li key={sample.id}>
                      <button
                        type="button"
                        className={loaded?.id === sample.id ? "is-active" : ""}
                        onClick={() => loadSample(sample)}
                      >
                        <img src={sample.image_url} alt="" />
                        <span>
                          <strong>{sample.title}</strong>
                          <em>
                            {sample.role} · {sample.split}
                          </em>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </aside>

          <section className="stage">
            <div className="stage-head">
              <h2>Inspection image</h2>
              {loaded ? (
                <p>
                  {loaded.width} × {loaded.height} px · {loaded.detail}
                </p>
              ) : (
                <p>Upload a product image or choose a sample to begin.</p>
              )}
              {inspection ? (
                <div className="toggle-row">
                  <button type="button" className={!showOverlay ? "is-active" : ""} onClick={() => setShowOverlay(false)}>
                    Source
                  </button>
                  <button type="button" className={showOverlay ? "is-active" : ""} onClick={() => setShowOverlay(true)}>
                    Overlay
                  </button>
                </div>
              ) : null}
            </div>
            <div className="viewport">
              {loaded && displayUrl ? (
                <div className="overlay-frame">
                  <img src={displayUrl} alt={loaded.title} />
                </div>
              ) : (
                <div className="empty">
                  <p>No image loaded.</p>
                  <p>Uploads are checked for type, size, and decode failures before they are stored.</p>
                </div>
              )}
            </div>
          </section>

          <aside className="panel">
            <h2>Findings</h2>
            {inspection ? (
              <>
                <dl className="meta">
                  <div>
                    <dt>Experimental disposition</dt>
                    <dd className={`disp ${inspection.disposition}`}>{inspection.disposition}</dd>
                  </div>
                  <div>
                    <dt>Defect percentage</dt>
                    <dd>{inspection.defect_percent.toFixed(4)}%</dd>
                  </div>
                  <div>
                    <dt>Formula</dt>
                    <dd>
                      100 × {inspection.defect_area_px} / {inspection.inspected_area_px} px
                    </dd>
                  </div>
                  <div>
                    <dt>Categories</dt>
                    <dd>{inspection.categories?.join(", ") || "none"}</dd>
                  </div>
                </dl>
                {inspection.findings.length === 0 ? (
                  <p className="muted">No regions passed the documented area threshold.</p>
                ) : (
                  <ol className="findings">
                    {inspection.findings.map((region) => (
                      <li key={`${region.x}-${region.y}-${region.w}`}>
                        <strong>
                          {region.category} · ({region.x}, {region.y}) {region.w}×{region.h} px
                        </strong>
                        <span>
                          area {region.area_px} px · centroid ({region.cx}, {region.cy})
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </>
            ) : (
              <p className="muted">Run an inspection to categorize suspected defects.</p>
            )}
            <p className="note">
              Defect percentage is mask area divided by inspected product area. Dispositions are experimental
              and are not a production accept/reject decision.
            </p>
          </aside>
        </main>
      )}
    </div>
  );
}
