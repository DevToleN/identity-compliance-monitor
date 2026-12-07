import { useCallback, useEffect, useMemo, useState } from "react";

type Category = "identity" | "patch" | "backup";
type Severity = "critical" | "high" | "medium" | "low";

interface Violation {
  id: string;
  category: Category;
  severity: Severity;
  title: string;
  description: string;
  resource: string;
  owner: string;
  detected_at: string;
}

interface Summary {
  compliance_score: number;
  counts: Record<Category, number>;
  total_violations: number;
  evaluated_controls: number;
  backup_health: number;
  trend: { date: string; score: number | null }[];
}

interface WeeklyReport {
  summary: string;
  compliance_score: number;
  counts: Record<Category, number>;
  generated_at: string;
  csv_url: string;
}

async function getJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

const categoryLabels: Record<Category, string> = {
  identity: "Identity",
  patch: "Patching",
  backup: "Backups",
};

const severityStyles: Record<Severity, string> = {
  critical: "bg-rose-50 text-rose-700 ring-rose-200",
  high: "bg-amber-50 text-amber-700 ring-amber-200",
  medium: "bg-blue-50 text-blue-700 ring-blue-200",
  low: "bg-slate-100 text-slate-600 ring-slate-200",
};

function App() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [violations, setViolations] = useState<Violation[]>([]);
  const [report, setReport] = useState<WeeklyReport | null>(null);
  const [category, setCategory] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const refresh = useCallback(async () => {
    setError("");
    try {
      const [nextSummary, nextViolations, nextReport] = await Promise.all([
        getJson<Summary>("/api/summary"),
        getJson<{ items: Violation[] }>("/api/violations"),
        getJson<WeeklyReport>("/api/report/weekly"),
      ]);
      setSummary(nextSummary);
      setViolations(nextViolations.items);
      setReport(nextReport);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load compliance data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const filteredViolations = useMemo(
    () =>
      violations.filter(
        (item) =>
          (category === "all" || item.category === category) &&
          (severity === "all" || item.severity === severity),
      ),
    [category, severity, violations],
  );

  async function runCheck() {
    setRunning(true);
    setError("");
    try {
      await getJson("/api/checks/run", { method: "POST" });
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The compliance check failed.");
    } finally {
      setRunning(false);
    }
  }

  async function copyReport() {
    if (!report) return;
    try {
      await navigator.clipboard.writeText(report.summary);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setError("Could not copy the report. Check browser clipboard permissions.");
    }
  }

  const lastChecked = report
    ? new Date(report.generated_at).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—";

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-5 py-4 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-lg font-bold text-white">C</div>
            <div>
              <p className="text-sm font-bold tracking-tight text-ink">Infrastructure Compliance</p>
              <p className="text-xs text-muted">Identity · Patching · Backup assurance</p>
            </div>
          </div>
          <div className="hidden items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 sm:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            Monitoring active
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1440px] px-5 py-8 sm:px-8">
        <div className="mb-7 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-blue-700">ICT operations</p>
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Compliance overview</h1>
            <p className="mt-1 text-sm text-muted">A live view of safeguards across your organization.</p>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs text-muted">Updated {lastChecked}</span>
            <button
              onClick={() => void runCheck()}
              disabled={running || loading}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <span className={running ? "animate-spin" : ""}>↻</span>
              {running ? "Checking…" : "Run compliance check"}
            </button>
          </div>
        </div>

        {error && (
          <div role="alert" className="mb-5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        {loading && !summary ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-sm text-muted shadow-card">Loading compliance data…</div>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <KpiCard
                label="Compliance score"
                value={`${summary?.compliance_score ?? 0}%`}
                detail="Across monitored controls"
                accent="blue"
                icon="✓"
              />
              <KpiCard
                label="Stale accounts"
                value={summary?.counts.identity ?? 0}
                detail="Inactive for more than 30 days"
                accent="violet"
                icon="ID"
              />
              <KpiCard
                label="Overdue patches"
                value={summary?.counts.patch ?? 0}
                detail="Critical updates past due"
                accent="amber"
                icon="↑"
              />
              <KpiCard
                label="Backup health"
                value={`${summary?.backup_health ?? 0}%`}
                detail={`${summary?.counts.backup ?? 0} backup concerns found`}
                accent="green"
                icon="◉"
              />
            </section>

            <section className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(320px,0.85fr)]">
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card">
                <div className="flex flex-col gap-4 border-b border-slate-100 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h2 className="font-bold text-ink">Flagged issues</h2>
                    <p className="mt-1 text-xs text-muted">{filteredViolations.length} items need review</p>
                  </div>
                  <div className="flex gap-2">
                    <label className="sr-only" htmlFor="category-filter">Filter by category</label>
                    <select id="category-filter" value={category} onChange={(event) => setCategory(event.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-ink outline-none focus:border-blue-400">
                      <option value="all">All categories</option>
                      <option value="identity">Identity</option>
                      <option value="patch">Patching</option>
                      <option value="backup">Backups</option>
                    </select>
                    <label className="sr-only" htmlFor="severity-filter">Filter by severity</label>
                    <select id="severity-filter" value={severity} onChange={(event) => setSeverity(event.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-ink outline-none focus:border-blue-400">
                      <option value="all">All severities</option>
                      <option value="critical">Critical</option>
                      <option value="high">High</option>
                      <option value="medium">Medium</option>
                      <option value="low">Low</option>
                    </select>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[690px] text-left text-sm">
                    <thead className="bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-5 py-3 font-semibold">Issue</th>
                        <th className="px-4 py-3 font-semibold">Category</th>
                        <th className="px-4 py-3 font-semibold">Severity</th>
                        <th className="px-4 py-3 font-semibold">Owner / system</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredViolations.map((item) => (
                        <tr key={item.id} className="align-top hover:bg-slate-50/70">
                          <td className="px-5 py-4">
                            <p className="font-semibold text-ink">{item.title}</p>
                            <p className="mt-1 max-w-md text-xs leading-5 text-muted">{item.description}</p>
                          </td>
                          <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">{categoryLabels[item.category]}</td>
                          <td className="px-4 py-4">
                            <span className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase ring-1 ring-inset ${severityStyles[item.severity]}`}>
                              {item.severity}
                            </span>
                          </td>
                          <td className="px-4 py-4 text-xs text-slate-600">{item.resource}</td>
                        </tr>
                      ))}
                      {filteredViolations.length === 0 && (
                        <tr>
                          <td colSpan={4} className="px-5 py-12 text-center text-sm text-muted">
                            No issues match these filters.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="flex flex-col gap-6">
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card">
                  <div className="flex items-start justify-between">
                    <div>
                      <h2 className="font-bold text-ink">7-day compliance trend</h2>
                      <p className="mt-1 text-xs text-muted">Score from completed scans</p>
                    </div>
                    <span className="rounded-md bg-blue-50 px-2 py-1 text-[10px] font-bold uppercase tracking-wide text-blue-700">Last 7 days</span>
                  </div>
                  <div className="mt-7 flex h-32 items-end justify-between gap-2 border-b border-slate-100 pb-2">
                    {(summary?.trend ?? []).map((point) => (
                      <div key={point.date} className="flex h-full flex-1 flex-col items-center justify-end gap-2">
                        <div className="flex h-full w-full items-end justify-center">
                          <div
                            title={point.score == null ? "No scan" : `${point.score}%`}
                            className={`w-full max-w-8 rounded-t-md ${point.score == null ? "bg-slate-100" : "bg-blue-500"}`}
                            style={{ height: `${point.score == null ? 8 : Math.max(12, point.score)}%` }}
                          />
                        </div>
                        <span className="text-[10px] text-muted">
                          {new Date(`${point.date}T12:00:00`).toLocaleDateString(undefined, { weekday: "short" })}
                        </span>
                      </div>
                    ))}
                  </div>
                  <p className="mt-3 text-[11px] text-muted">A blank day means no scan was recorded.</p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="mb-2 inline-flex rounded-lg bg-indigo-50 p-2 text-indigo-700">✦</div>
                      <h2 className="font-bold text-ink">Weekly executive summary</h2>
                      <p className="mt-1 text-xs text-muted">A plain-language view for leadership</p>
                    </div>
                  </div>
                  <p className="mt-4 text-sm leading-6 text-slate-600">{report?.summary ?? "Preparing your weekly summary…"}</p>
                  <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                    <button onClick={() => void copyReport()} disabled={!report} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50">
                      {copied ? "Copied" : "Copy summary"}
                    </button>
                    <a href={report?.csv_url ?? "/api/report/weekly?format=csv"} className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-slate-700">
                      Export CSV
                    </a>
                  </div>
                </div>
              </div>
            </section>
          </>
        )}
        <footer className="mt-8 flex flex-col justify-between gap-2 border-t border-slate-200 py-5 text-[11px] text-muted sm:flex-row">
          <span>Compliance Monitor · Internal ICT operations view</span>
          <span>Audit runs are retained as immutable records.</span>
        </footer>
      </main>
    </div>
  );
}

function KpiCard({
  label,
  value,
  detail,
  accent,
  icon,
}: {
  label: string;
  value: string | number;
  detail: string;
  accent: "blue" | "violet" | "amber" | "green";
  icon: string;
}) {
  const accents = {
    blue: "bg-blue-50 text-blue-700",
    violet: "bg-violet-50 text-violet-700",
    amber: "bg-amber-50 text-amber-700",
    green: "bg-emerald-50 text-emerald-700",
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card">
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold text-muted">{label}</p>
        <div className={`grid h-9 min-w-9 place-items-center rounded-lg px-2 text-xs font-bold ${accents[accent]}`}>{icon}</div>
      </div>
      <p className="mt-4 text-3xl font-bold tracking-tight text-ink">{value}</p>
      <p className="mt-1 text-xs text-muted">{detail}</p>
    </div>
  );
}

export default App;
