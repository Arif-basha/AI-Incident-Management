import type { Metadata } from "next";
import { FlaskConical } from "lucide-react";
import { MetricsRadar } from "@/components/charts/charts";
import { EmptyState, Card, CardHeader, PageHeader } from "@/components/ui/card";
import { backendData } from "@/lib/backend";
import { cn } from "@/lib/cn";
import { score } from "@/lib/format";
import { EVAL_METRICS, type EvaluationSummary } from "@/lib/types";
import { RunEvaluation } from "./run-evaluation";

export const metadata: Metadata = { title: "Model evaluation" };

const LABELS: Record<string, string> = {
  faithfulness: "Faithfulness",
  answer_relevancy: "Answer relevancy",
  contextual_relevancy: "Contextual relevancy",
  contextual_precision: "Contextual precision",
  contextual_recall: "Contextual recall",
  overall_score: "Overall",
};

function tone(v?: number | null): string {
  if (v === null || v === undefined) return "text-fg-dim";
  return v >= 0.8 ? "text-ok" : v >= 0.6 ? "text-warn" : "text-bad";
}

export default async function EvaluationPage() {
  const data = await backendData<EvaluationSummary>("/admin/evaluations", { total_cases: 0, averages: {}, results: [] });
  const hasData = data.total_cases > 0;
  const radar = EVAL_METRICS.map((m) => ({ metric: LABELS[m], value: data.averages[m] ?? 0 }));
  const overall = data.averages.overall_score;

  return (
    <>
      <PageHeader
        eyebrow="Insights"
        title="Model evaluation"
        description="DeepEval metrics for the RAG + LLM pipeline, measured on the latest run."
        actions={<RunEvaluation />}
      />

      {!hasData ? (
        <EmptyState icon={<FlaskConical className="size-6" />} title="No evaluation runs yet" description="Run an evaluation to score faithfulness, relevancy, precision and recall." />
      ) : (
        <>
          <section aria-label="Latest metrics" className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
            {[...EVAL_METRICS, "overall_score" as const].map((m, i) => {
              const v = data.averages[m];
              return (
                <div key={m} className={cn("glass rounded-2xl p-5 animate-fade-up", m === "overall_score" && "border-brand-400/40 bg-brand-500/10")} style={{ animationDelay: `${i * 50}ms` }}>
                  <p className="text-[13px] text-fg-muted">{LABELS[m]}</p>
                  <p className={cn("mt-2 text-3xl font-semibold tabular-nums", tone(v))}>{score(v)}</p>
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
                    <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-cyan-400" style={{ width: `${Math.min(100, Math.max(0, (v ?? 0) * 100))}%` }} />
                  </div>
                </div>
              );
            })}
          </section>

          <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.4fr]">
            <Card as="section">
              <CardHeader title="Metric profile" description={overall != null ? `Overall score ${score(overall)}` : undefined} />
              <div className="h-80 p-2" role="img" aria-label="Radar chart of the five evaluation metrics">
                <MetricsRadar data={radar} />
              </div>
            </Card>

            <Card as="section" className="overflow-hidden">
              <CardHeader title="Test cases" description={`${data.total_cases} cases in the latest run`} />
              <div className="max-h-80 overflow-auto">
                <table className="w-full min-w-[640px] text-sm">
                  <caption className="sr-only">Per-test-case evaluation scores</caption>
                  <thead className="sticky top-0 bg-ink-850/95 backdrop-blur">
                    <tr className="text-left text-xs uppercase tracking-wider text-fg-dim">
                      <th scope="col" className="px-5 py-3 font-medium">Case</th>
                      {EVAL_METRICS.map((m) => (
                        <th key={m} scope="col" className="px-3 py-3 text-right font-medium">
                          {LABELS[m].split(" ").map((w) => w[0]).join("").toUpperCase()}
                        </th>
                      ))}
                      <th scope="col" className="px-5 py-3 text-right font-medium">Overall</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.results.map((r) => (
                      <tr key={r.test_case_id} className="transition-colors hover:bg-white/[0.03]">
                        <th scope="row" className="max-w-[180px] truncate px-5 py-3 text-left font-mono text-xs font-normal text-fg-muted">{r.test_case_id}</th>
                        {EVAL_METRICS.map((m) => (
                          <td key={m} className={cn("px-3 py-3 text-right tabular-nums", tone(r[m]))}>{score(r[m])}</td>
                        ))}
                        <td className={cn("px-5 py-3 text-right font-semibold tabular-nums", tone(r.overall_score))}>{score(r.overall_score)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="border-t border-line px-5 py-3 text-xs text-fg-dim">F = Faithfulness · AR = Answer relevancy · CR = Contextual relevancy · CP = Contextual precision · CR = Contextual recall (in column order)</p>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
