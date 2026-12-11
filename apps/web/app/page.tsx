"use client";
import {
  Activity,
  AlertTriangle,
  ArrowDownToLine,
  ArrowRight,
  BarChart3,
  BookOpen,
  Boxes,
  CircleHelp,
  Clock3,
  Database,
  FileCheck2,
  FileText,
  FlaskConical,
  Gauge,
  GitCompareArrows,
  HeartPulse,
  LayoutDashboard,
  ListChecks,
  LoaderCircle,
  Moon,
  MoreHorizontal,
  Play,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

type Population = {
  population_id: string;
  created_at: string;
  requested_patients: number;
  generated_patients: number;
  cohort_membership?: { patients_with_condition: number | null };
  derived_evidence?: {
    patients_with_condition?: number;
    condition_snomed?: string;
  };
  seed: number;
  module_enabled: string | null;
  cohort_selection: string;
  region: string;
  artifact_sha256: string;
  elapsed_seconds: number;
};
type Env = {
  fhir_server: {
    available: boolean;
    reason?: string;
    base_url?: string;
    fhir_version?: string;
  };
  validator_configured: boolean;
  synthea_configured: boolean;
};
type ValidationEvidence = {
  validation_id: string;
  status: string;
  conforms?: boolean | null;
  structural_conforms?: boolean;
  reason?: string;
  resource_count?: number;
  issues?: {
    severity: string;
    code: string;
    diagnostics?: string;
    expression?: string[];
  }[];
};
type Overview = {
  populations: Population[];
  ingestions: {
    population_id: string;
    status: string;
    resource_counts?: Record<string, number>;
    resource_total?: number;
  }[];
  population_count: number;
  metrics: Record<string, number | null>;
  metrics_note: string;
};
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const groups = [
  {
    label: "WORKSPACE",
    items: [
      ["Overview", LayoutDashboard],
      ["Populations", Users],
      ["Patients", HeartPulse],
      ["Resources", Boxes],
    ],
  },
  {
    label: "VALIDATION",
    items: [
      ["Conformance", ShieldCheck],
      ["Fault Lab", FlaskConical],
      ["Test Runs", ListChecks],
      ["Bulk Export", ArrowDownToLine],
      ["Regression", GitCompareArrows],
    ],
  },
  {
    label: "SYSTEM",
    items: [
      ["Reports", FileText],
      ["Settings", Settings2],
      ["Documentation", BookOpen],
    ],
  },
] as const;
const stages = [
  ["Population", Users],
  ["Baseline", Database],
  ["Validate", ShieldCheck],
  ["Fault lab", FlaskConical],
  ["Test suite", ListChecks],
  ["Bulk export", ArrowDownToLine],
  ["Release gate", Gauge],
] as const;
export default function Home() {
  const [theme, setTheme] = useState<"dark" | "light">("dark"),
    [availableModules, setAvailableModules] = useState<string[]>([]),
    [selectedPopulation, setSelectedPopulation] = useState(""),
    [validating, setValidating] = useState(false),
    [validationEvidence, setValidationEvidence] =
      useState<ValidationEvidence | null>(null);
  const [region, setRegion] = useState("Massachusetts"),
    [referenceDate, setReferenceDate] = useState("20240101"),
    [clinicianSeed, setClinicianSeed] = useState(""),
    [active, setActive] = useState("Overview"),
    [overview, setOverview] = useState<Overview | null>(null),
    [environment, setEnvironment] = useState<Env | null>(null),
    [loading, setLoading] = useState(true),
    [creating, setCreating] = useState(false),
    [ingesting, setIngesting] = useState(""),
    [error, setError] = useState(""),
    [count, setCount] = useState(100),
    [seed, setSeed] = useState(42042),
    [module, setModule] = useState("diabetes"),
    [search, setSearch] = useState("");
  async function refresh() {
    setLoading(true);
    try {
      const [o, e, m] = await Promise.all([
        fetch(`${API}/api/overview`),
        fetch(`${API}/api/environment`),
        fetch(`${API}/api/modules`),
      ]);
      if (!o.ok || !e.ok)
        throw new Error(
          "Workbench API is not responding. Start the API with make dev.",
        );
      const overviewData = await o.json();
      setOverview(overviewData);
      setEnvironment(await e.json());
      const discoveredModules = (await m.json()).items || [];
      setAvailableModules(discoveredModules);
      if (!selectedPopulation && overviewData.populations?.length)
        setSelectedPopulation(overviewData.populations[0].population_id);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Unable to load workbench data.",
      );
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  async function runValidation() {
    if (!selectedPopulation) return;
    setValidating(true);
    setValidationEvidence(null);
    setError("");
    try {
      const response = await fetch(`${API}/api/validation`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ population_id: selectedPopulation }),
      });
      const body = await response.json();
      if (!response.ok)
        throw new Error(body.detail || "Validation could not run.");
      setValidationEvidence(body);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Validation failed.");
    } finally {
      setValidating(false);
    }
  }
  async function ingestPopulation(id: string) {
    setIngesting(id);
    setError("");
    try {
      const response = await fetch(`${API}/api/populations/${id}/ingest`, {
        method: "POST",
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Ingestion failed.");
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ingestion failed.");
    } finally {
      setIngesting("");
    }
  }
  async function generate() {
    setCreating(true);
    setError("");
    try {
      const response = await fetch(`${API}/api/populations`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          count,
          seed,
          module,
          region,
          reference_date: referenceDate,
          clinician_seed: clinicianSeed ? Number(clinicianSeed) : null,
        }),
      });
      const body = await response.json();
      if (!response.ok)
        throw new Error(body.detail || "Population generation failed.");
      await refresh();
      setActive("Populations");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed.");
    } finally {
      setCreating(false);
    }
  }
  const filtered = useMemo(
    () =>
      overview?.populations.filter((p) =>
        p.population_id.toLowerCase().includes(search.toLowerCase()),
      ) || [],
    [overview, search],
  );
  const ingestedCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const run of overview?.ingestions || []) {
      if (run.status !== "complete") continue;
      for (const [kind, count] of Object.entries(run.resource_counts || {}))
        counts[kind] = (counts[kind] || 0) + count;
    }
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 7);
  }, [overview]);
  return (
    <div className={`shell ${theme}`} data-theme={theme}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brandmark">
            <Activity size={19} />
          </div>
          <div>
            <strong>FHIR Workbench</strong>
            <small>Integration confidence</small>
          </div>
        </div>
        {groups.map((group) => (
          <div key={group.label}>
            <div className="nav-label">{group.label}</div>
            <nav className="nav" aria-label={group.label}>
              {group.items.map(([label, Icon]) => (
                <button
                  key={label}
                  className={active === label ? "active" : ""}
                  onClick={() => setActive(label)}
                  aria-current={active === label ? "page" : undefined}
                >
                  <Icon />
                  <span>{label}</span>
                </button>
              ))}
            </nav>
          </div>
        ))}
        <div className="sidebar-foot">
          <div className="synthetic-tag">
            <i className="dot" /> Synthetic data only
          </div>
          <div className="profile">
            <div className="avatar">FW</div>
            <div>
              <strong style={{ fontSize: 11 }}>Local workspace</strong>
              <small>Developer edition</small>
            </div>
            <MoreHorizontal
              size={17}
              style={{ marginLeft: "auto", color: "#778491" }}
            />
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="crumb">
            Workbench{" "}
            <span style={{ color: "#56616c", padding: "0 8px" }}>/</span>{" "}
            <b>{active}</b>
          </div>
          <div className="top-actions">
            <div className="env">
              <i
                className="dot"
                style={{
                  background: environment?.fhir_server.available
                    ? "var(--green)"
                    : "var(--amber)",
                }}
              />
              {environment?.fhir_server.available
                ? "FHIR server connected"
                : "FHIR server offline"}
            </div>
            <button
              className="iconbtn"
              aria-label="Search"
              onClick={() => setActive("Resources")}
            >
              <Search size={15} />
            </button>
            <button
              className="iconbtn"
              aria-label="Help"
              onClick={() => setActive("Documentation")}
            >
              <CircleHelp size={15} />
            </button>
            <button
              className="iconbtn"
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              <Moon size={14} />
            </button>
          </div>
        </header>
        <div className="page">
          <div className="page-head">
            <div>
              <div className="eyebrow">LOCAL INTEGRATION WORKSPACE</div>
              <h1>{active === "Overview" ? "Release readiness" : active}</h1>
              <div className="subtitle">
                Synthetic patients. Real integration confidence.
              </div>
            </div>
            <button
              className="btn primary"
              onClick={() => {
                setActive("Populations");
                setError("");
              }}
            >
              <Plus size={14} /> New population
            </button>
          </div>
          {error && (
            <div
              className="error"
              role="alert"
              style={{
                marginBottom: 14,
                display: "flex",
                gap: 8,
                alignItems: "center",
              }}
            >
              <AlertTriangle size={15} />
              {error}
              <button
                className="iconbtn"
                style={{ marginLeft: "auto" }}
                onClick={() => setError("")}
                aria-label="Dismiss"
              >
                <X size={13} />
              </button>
            </div>
          )}
          {active === "Overview" && (
            <>
              <section className="verdict">
                <div>
                  <div className="eyebrow">
                    RELEASE GATE · EVIDENCE REQUIRED
                  </div>
                  <h2>Readiness is inconclusive</h2>
                  <p>
                    A release verdict appears after a real population, official
                    profile validation, fault checks, and export reconciliation
                    have completed.
                  </p>
                </div>
                <span className="verdict-pill">INCONCLUSIVE</span>
              </section>
              <div className="kpis">
                {(
                  [
                    {
                      label: "Generated patients",
                      value: overview?.metrics?.patients,
                      foot: "From verified Synthea bundles",
                      Icon: Users,
                    },
                    {
                      label: "FHIR resources",
                      value: overview?.metrics?.resources,
                      foot: "Counted from generated bundles",
                      Icon: Boxes,
                    },
                    {
                      label: "Conformance",
                      value: overview?.metrics?.conformance_rate,
                      foot: "Official validation required",
                      Icon: FileCheck2,
                    },
                    {
                      label: "Fault detection",
                      value: overview?.metrics?.fault_detection_rate,
                      foot: "No fault run yet",
                      Icon: FlaskConical,
                    },
                  ] satisfies {
                    label: string;
                    value: number | null | undefined;
                    foot: string;
                    Icon: LucideIcon;
                  }[]
                ).map(({ label, value, foot, Icon }) => (
                  <div className="card kpi" key={label}>
                    <div className="kpi-top">
                      <span>{label}</span>
                      <Icon size={15} />
                    </div>
                    <div className="kpi-value" style={{ color: "#71808d" }}>
                      {value == null
                        ? "—"
                        : label === "Conformance" || label === "Fault detection"
                          ? `${value}%`
                          : Number(value).toLocaleString()}
                    </div>
                    <div className="kpi-foot">{foot}</div>
                  </div>
                ))}
              </div>
              <div className="layout-two">
                <section className="card section-card">
                  <div className="section-title">
                    <h3>Execution pipeline</h3>
                    <span>
                      {overview?.population_count
                        ? "Population evidence available"
                        : "Awaiting first run"}
                    </span>
                  </div>
                  <div className="pipeline">
                    {stages
                      .map(([label, Icon], i) => (
                        <div
                          className={`stage ${i === 0 && overview?.population_count ? "done" : ""}`}
                          key={label}
                        >
                          <div className="stage-icon">
                            <Icon />
                          </div>
                          <label>{label}</label>
                        </div>
                      ))
                      .flatMap((node, i) =>
                        i === stages.length - 1
                          ? [node]
                          : [
                              node,
                              <div className="connector" key={`line-${i}`} />,
                            ],
                      )}
                  </div>
                  <div className="notice">
                    {loading
                      ? "Checking local services…"
                      : environment?.fhir_server.available
                        ? `Connected to FHIR ${environment.fhir_server.fhir_version || "server"}.`
                        : (
                            <>
                              FHIR server unavailable. Start local infrastructure
                              with <code>docker compose up -d</code>.
                            </>
                          )}
                  </div>
                </section>
                <section className="card section-card">
                  <div className="section-title">
                    <h3>Resource distribution</h3>
                    <span>From ingested resources</span>
                  </div>
                  <div
                    className="resource-bars"
                    aria-label="Ingested FHIR resources"
                  >
                    {ingestedCounts.length ? (
                      ingestedCounts.map(([kind, total]) => (
                        <div className="resource-bar" key={kind}>
                          <span>{kind}</span>
                          <div>
                            <i
                              style={{
                                width: `${Math.max(4, (total / ingestedCounts[0][1]) * 100)}%`,
                              }}
                            />
                          </div>
                          <b>{total.toLocaleString()}</b>
                        </div>
                      ))
                    ) : (
                      <div className="chart-empty">
                        <BarChart3 size={22} />
                        <strong>No ingested resource evidence yet</strong>
                        <span>
                          Counts appear after an immutable generated baseline is
                          ingested.
                        </span>
                      </div>
                    )}
                  </div>
                </section>
              </div>
              <section className="card table-card">
                <div className="table-head">
                  <h3>Recent populations</h3>
                  <button
                    className="btn"
                    onClick={() => setActive("Populations")}
                  >
                    View populations <ArrowRight size={13} />
                  </button>
                </div>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Population</th>
                      <th>Patients</th>
                      <th>Seed</th>
                      <th>Module</th>
                      <th>Created</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(overview?.populations || []).slice(0, 4).map((p) => (
                      <tr key={p.population_id}>
                        <td className="mono">{p.population_id}</td>
                        <td>{p.generated_patients}</td>
                        <td className="mono">{p.seed}</td>
                        <td>{p.module_enabled || p.cohort_selection}</td>
                        <td>{new Date(p.created_at).toLocaleString()}</td>
                        <td>
                          <span className="status">Generated</span>
                        </td>
                      </tr>
                    ))}
                    {!overview?.populations.length && (
                      <tr>
                        <td className="empty-row" colSpan={6}>
                          {loading
                            ? "Loading actual run history…"
                            : "No populations generated yet. Start with the default seeded cohort."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </section>
            </>
          )}
          {active === "Populations" && (
            <div className="page-content">
              <section className="card section-card">
                <div className="section-title">
                  <div>
                    <h3>Generate a synthetic population</h3>
                    <span>
                      Generation executes Synthea locally and records source
                      hashes. The diabetes preset uses Synthea’s built-in
                      active-condition keep module; module-only selections can
                      still produce zero cohort members.
                    </span>
                  </div>
                  <Sparkles size={16} color="var(--teal)" />
                </div>
                <div className="form-row">
                  <div className="field">
                    <label htmlFor="count">Population size</label>
                    <select
                      id="count"
                      value={count}
                      onChange={(e) => setCount(Number(e.target.value))}
                    >
                      <option value={100}>100 patients</option>
                      <option value={500}>500 patients</option>
                      <option value={1000}>1,000 patients</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="seed">Random seed</label>
                    <input
                      id="seed"
                      type="number"
                      value={seed}
                      onChange={(e) => setSeed(Number(e.target.value))}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="region">Region</label>
                    <input
                      id="region"
                      value={region}
                      onChange={(e) => setRegion(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="reference-date">Simulation date</label>
                    <input
                      id="reference-date"
                      value={referenceDate}
                      pattern="[0-9]{8}"
                      aria-describedby="date-help"
                      onChange={(e) => setReferenceDate(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="clinician-seed">
                      Clinician seed (optional)
                    </label>
                    <input
                      id="clinician-seed"
                      value={clinicianSeed}
                      type="number"
                      onChange={(e) => setClinicianSeed(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="module">Cohort configuration</label>
                    <select
                      id="module"
                      value={module}
                      onChange={(e) => setModule(e.target.value)}
                    >
                      <option value="diabetes">
                        Diabetes cohort · active diabetes filter
                      </option>
                      <option value="general">
                        General population · all default modules
                      </option>
                      {availableModules
                        .filter(
                          (name) => !["diabetes", "general"].includes(name),
                        )
                        .map((name) => (
                          <option key={name} value={name}>
                            Module · {name}
                          </option>
                        ))}
                    </select>
                  </div>
                  <button
                    className="btn primary"
                    onClick={generate}
                    disabled={creating}
                  >
                    {creating ? (
                      <LoaderCircle size={14} className="animate-spin" />
                    ) : (
                      <Play size={13} />
                    )}
                    Generate population
                  </button>
                </div>
                <div className="notice">
                  <strong>Reproducibility:</strong> A fixed seed improves
                  repeatability, but output equivalence is not assumed. The
                  manifest includes exact artifact hashes and records the
                  executed inputs.
                </div>
              </section>
              <div className="section-title" style={{ margin: "6px 1px -7px" }}>
                <h3>Population manifests</h3>
                <div className="field">
                  <input
                    aria-label="Search populations"
                    placeholder="Filter by population ID"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
              </div>
              {filtered.map((p) => (
                <div className="card population" key={p.population_id}>
                  <div>
                    <strong className="mono">{p.population_id}</strong>
                    <small>
                      {p.generated_patients} generated · {p.requested_patients}{" "}
                      requested · seed {p.seed} ·{" "}
                      {p.module_enabled || p.cohort_selection} · {p.region}
                    </small>
                    <small>
                      SHA-256 <span className="mono">{p.artifact_sha256}</span>
                    </small>
                  </div>
                  <div
                    style={{ display: "flex", alignItems: "center", gap: 9 }}
                  >
                    <span className="status">
                      {(() => {
                        const ing = overview?.ingestions?.find(
                          (i) => i.population_id === p.population_id,
                        );
                        if (!ing) return "Generated";
                        if (ing.status === "complete") return "Ingested";
                        if (ing.status === "failed") return "Ingestion failed";
                        return ing.status;
                      })()}
                    </span>
                    <button
                      className="btn"
                      disabled={
                        ingesting === p.population_id ||
                        !environment?.fhir_server.available
                      }
                      onClick={() => void ingestPopulation(p.population_id)}
                    >
                      {ingesting === p.population_id ? (
                        <LoaderCircle size={13} className="animate-spin" />
                      ) : (
                        <Database size={13} />
                      )}
                      Ingest baseline
                    </button>
                  </div>
                </div>
              ))}
              {!filtered.length && (
                <div className="card chart-empty" style={{ height: 170 }}>
                  {loading
                    ? "Loading manifests…"
                    : "No population manifests. Configure Synthea and generate a population to begin."}
                </div>
              )}
            </div>
          )}
          {active === "Patients" && <ResourcePage type="Patient" api={API} />}
          {active === "Resources" && <ResourcePage api={API} />}
          {active === "Conformance" && (
            <div className="page-content">
              <div className="card section-card">
                <div className="section-title">
                  <h3>Official FHIR validation</h3>
                  <span>FHIR R4 4.0.1 · US Core 6.1.0</span>
                </div>
                <div className="form-row">
                  <div className="field">
                    <label htmlFor="validation-population">
                      Verified generated population
                    </label>
                    <select
                      id="validation-population"
                      value={selectedPopulation}
                      onChange={(e) => setSelectedPopulation(e.target.value)}
                    >
                      <option value="">Choose a generated population</option>
                      {overview?.populations.map((p) => (
                        <option key={p.population_id} value={p.population_id}>
                          {p.population_id} · {p.generated_patients} patients
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    className="btn primary"
                    onClick={() => void runValidation()}
                    disabled={
                      validating ||
                      !selectedPopulation ||
                      !environment?.validator_configured
                    }
                  >
                    {validating ? (
                      <LoaderCircle size={14} className="animate-spin" />
                    ) : (
                      <ShieldCheck size={14} />
                    )}
                    Validate population
                  </button>
                </div>
                {!environment?.validator_configured ? (
                  <div className="chart-empty" style={{ height: 135 }}>
                    <strong>Official validator not configured</strong>
                    <span>
                      Run <code>make setup</code> to install the official HL7
                      FHIR Validator CLI. No substitute validator is used.
                    </span>
                  </div>
                ) : !overview?.populations.length ? (
                  <div className="chart-empty" style={{ height: 135 }}>
                    <strong>Generate a population first</strong>
                    <span>
                      Validation only accepts the workbench’s locally generated,
                      manifest-verified populations.
                    </span>
                  </div>
                ) : null}
                {validationEvidence && (
                  <div className="notice" role="status">
                    <strong>{validationEvidence.status.toUpperCase()}</strong> ·{" "}
                    {validationEvidence.status === "inconclusive"
                      ? `Structural/profile errors not found; terminology checks inconclusive`
                      : validationEvidence.status === "failed"
                        ? "Structural/profile errors detected"
                        : validationEvidence.conforms
                          ? "No error or fatal issues reported"
                          : "Conformance issues detected"}{" "}
                    · {validationEvidence.resource_count ?? 0} resources ·{" "}
                    {validationEvidence.issues?.length ?? 0} issues
                  </div>
                )}
                {validationEvidence?.issues?.map((issue, index) => (
                  <div className="notice" key={`${issue.code}-${index}`}>
                    <strong>
                      {issue.severity.toUpperCase()} · {issue.code}
                    </strong>{" "}
                    {issue.diagnostics || ""}
                    {issue.expression?.length
                      ? ` — ${issue.expression.join(", ")}`
                      : ""}
                  </div>
                ))}
              </div>
              <div className="notice">
                FHIR Validator issues are retained as OperationOutcome evidence.
                Remote terminology resolution is disabled to keep patient
                resources local; terminology dependent results may be
                inconclusive.
              </div>
            </div>
          )}
          {active === "Fault Lab" && (
            <div className="page-content">
              <div className="card section-card">
                <div className="section-title">
                  <h3>Deterministic fault lab</h3>
                  <span>Faults operate on cloned baselines</span>
                </div>
                <div className="chart-empty">
                  <FlaskConical size={24} />
                  <strong>Requires an immutable population baseline</strong>
                  <span>
                    Generate and ingest a population before previewing or
                    applying a seed-controlled mutation.
                  </span>
                </div>
              </div>
            </div>
          )}
          {active === "Bulk Export" && (
            <div className="page-content">
              <div className="card section-card">
                <div className="section-title">
                  <h3>Bulk Data export</h3>
                  <span>Asynchronous $export · NDJSON reconciliation</span>
                </div>
                <div className="chart-empty">
                  <ArrowDownToLine size={24} />
                  <strong>
                    {environment?.fhir_server.available
                      ? "Capability discovery required"
                      : "FHIR server offline"}
                  </strong>
                  <span>
                    Export remains unavailable until the server advertises its
                    capabilities and a population is ingested.
                  </span>
                </div>
              </div>
            </div>
          )}
          {active === "Test Runs" && (
            <EvidencePage
              title="Test runs"
              description="Results are persisted from executed checks, with skipped and inconclusive states kept separate."
            />
          )}
          {active === "Regression" && (
            <EvidencePage
              title="Regression comparison"
              description="Run comparisons require the same population, profile package, and fault scenario to produce interpretable changes."
            />
          )}
          {active === "Reports" && (
            <EvidencePage
              title="Evidence reports"
              description="Offline reports are generated only from completed runs and include manifest hashes and known limitations."
            />
          )}
          {active === "Settings" && (
            <div className="page-content">
              <div className="card section-card">
                <div className="section-title">
                  <h3>Local environment</h3>
                  <span>Nothing is sent externally</span>
                </div>
                <div className="notice">
                  {environment?.fhir_server.available
                    ? `FHIR endpoint: ${environment.fhir_server.base_url || "configured"}`
                    : `FHIR server: offline`}
                </div>
                <div className="notice">
                  Synthea:{" "}
                  {environment?.synthea_configured
                    ? "Configured"
                    : "Set SYNTHEA_JAR"}{" "}
                  · HL7 Validator:{" "}
                  {environment?.validator_configured
                    ? "Configured"
                    : "Set FHIR_VALIDATOR_JAR"}{" "}
                  · Data boundary: synthetic only
                </div>
                <button
                  className="btn"
                  style={{ marginTop: 12 }}
                  onClick={() => void refresh()}
                >
                  <Activity size={13} /> Recheck services
                </button>
              </div>
            </div>
          )}
          {active === "Documentation" && (
            <div className="page-content">
              <div className="card section-card">
                <h3 style={{ marginTop: 0 }}>Getting started</h3>
                <p className="subtitle">
                  Start local services with <code>docker compose up -d</code>,
                  configure the official Synthea and HL7 validator JARs, then
                  run <code>make demo</code>.
                </p>
                <p className="subtitle">
                  Targets: FHIR R4 4.0.1 and US Core 6.1.0. Passing technical
                  checks do not represent regulatory certification or clinical
                  safety approval.
                </p>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
function ResourcePage({ type, api }: { type?: string; api: string }) {
  const [selectedType, setSelectedType] = useState(type || ""),
    [data, setData] = useState<{
      items: any[];
      total: number | null;
      available: boolean;
      reason?: string;
    }>({ items: [], total: null, available: false }),
    [busy, setBusy] = useState(true),
    [q, setQ] = useState("");
  useEffect(() => {
    setSelectedType(type || "");
  }, [type]);
  useEffect(() => {
    let canceled = false;
    setBusy(true);
    fetch(
      `${api}/api/resources${selectedType ? `?resource_type=${selectedType}` : ""}`,
    )
      .then((r) => r.json())
      .then((d) => {
        if (!canceled) setData(d);
      })
      .catch(() => {})
      .finally(() => {
        if (!canceled) setBusy(false);
      });
    return () => {
      canceled = true;
    };
  }, [api, selectedType]);
  return (
    <div className="page-content">
      <section className="card section-card">
        <div className="section-title">
          <div>
            <h3>{selectedType || "FHIR resource explorer"}</h3>
            <span>
              All records are read from the configured local FHIR server.
            </span>
          </div>
          <span className="status">Synthetic data only</span>
        </div>
        <div className="form-row">
          <div className="field">
            <label htmlFor="resource-search">FHIR ID or patient name</label>
            <input
              id="resource-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search server resources"
            />
          </div>
          <div className="field">
            <label htmlFor="resource-type">Resource type</label>
            <select
              id="resource-type"
              value={selectedType}
              onChange={(e) => setSelectedType(e.target.value)}
            >
              <option value="">All types</option>
              {[
                "Patient",
                "Encounter",
                "Observation",
                "Condition",
                "Procedure",
                "MedicationRequest",
                "DiagnosticReport",
              ].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </div>
          <span className="subtitle">
            {data.available
              ? `${data.total ?? data.items.length} results`
              : "FHIR unavailable"}
          </span>
        </div>
        <table className="table" style={{ marginTop: 15 }}>
          <thead>
            <tr>
              <th>Resource</th>
              <th>FHIR ID</th>
              <th>Profile</th>
              <th>Validation</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {data.items
              .filter((x) =>
                JSON.stringify(x).toLowerCase().includes(q.toLowerCase()),
              )
              .map((item, i) => (
                <tr key={`${item.resourceType}-${item.id}-${i}`}>
                  <td>{item.resourceType}</td>
                  <td className="mono">{item.id || "—"}</td>
                  <td>{item.meta?.profile?.join(", ") || "Not declared"}</td>
                  <td>
                    <span className="status">Not validated</span>
                  </td>
                  <td>
                    <button
                      className="iconbtn"
                      aria-label={`Inspect ${item.resourceType} ${item.id}`}
                      title="Resource JSON"
                      onClick={() =>
                        window.alert(JSON.stringify(item, null, 2))
                      }
                    >
                      <FileText size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            {!data.items.length && (
              <tr>
                <td colSpan={5} className="empty-row">
                  {busy
                    ? "Loading from local FHIR server…"
                    : !data.available
                      ? "Local FHIR server is offline. Start infrastructure with docker compose up -d to browse server resources."
                      : "No resources found. Ingest a generated synthetic population first."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
      <div className="notice">
        Resource data is synthetic. Validation status and profile declarations
        are reported from source evidence; no clinical correctness is implied.
      </div>
    </div>
  );
}
function EvidencePage({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="page-content">
      <div className="card chart-empty" style={{ height: 250 }}>
        <Clock3 size={24} />
        <strong>No completed run evidence yet</strong>
        <span>{description}</span>
      </div>
    </div>
  );
}
