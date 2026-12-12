import { BarList } from "@/components/charts/BarList";
import { ChartCard, LegendItem } from "@/components/charts/ChartCard";
import { ColumnChart } from "@/components/charts/ColumnChart";
import { MeterList } from "@/components/charts/MeterList";
import type { DashboardStats } from "@/types/api";

import { STATUS_LABELS } from "../../applications/labels";
import { FUNNEL_LABELS, SKILL_STATUS_LABELS, periodLabels, percent } from "../format";

type Charts = DashboardStats["charts"];

export function ApplicationsOverTime({ data }: { data: Charts["applications_over_time"] }) {
  const columns = data.points.map((p) => ({ key: p.period, value: p.submitted, ...periodLabels(p.period, data.interval) }));
  const total = data.points.reduce((sum, p) => sum + p.submitted, 0);
  return (
    <ChartCard
      title="Applications submitted over time"
      description={`Per ${data.interval}, by the date you applied.`}
      table={{ columns: [data.interval === "week" ? "Week of" : "Month", "Submitted"], rows: columns.map((c) => [c.title, c.value]) }}
      empty={total === 0 ? "No submitted applications in this period." : undefined}
    >
      <ColumnChart columns={columns} unit="submitted" />
    </ChartCard>
  );
}

export function Conversion({ funnel }: { funnel: Charts["funnel"] }) {
  const submitted = funnel.find((f) => f.stage === "submitted")?.count ?? 0;
  const stages = funnel.filter((f) => f.stage !== "submitted") as { stage: keyof typeof FUNNEL_LABELS; count: number }[];
  return (
    <ChartCard
      title="Conversion from submitted applications"
      description={`Out of ${submitted} submitted. A rejection counts as a response.`}
      table={{
        columns: ["Stage", "Applications", "Share of submitted"],
        rows: stages.map((s) => [FUNNEL_LABELS[s.stage], s.count, percent(submitted ? s.count / submitted : null)]),
      }}
      empty={submitted === 0 ? "No submitted applications in this period." : undefined}
    >
      <MeterList items={stages.map((s) => ({ key: s.stage, label: FUNNEL_LABELS[s.stage], part: s.count, whole: submitted }))} />
    </ChartCard>
  );
}

export function StatusDistribution({ rows }: { rows: Charts["status_distribution"] }) {
  const total = rows.reduce((sum, r) => sum + r.count, 0);
  return (
    <ChartCard
      title="Current status of applications"
      description="In pipeline order."
      table={{ columns: ["Status", "Applications"], rows: rows.map((r) => [STATUS_LABELS[r.status], r.count]) }}
      empty={total === 0 ? "No applications in this period." : undefined}
    >
      <BarList unit="applications" items={rows.map((r) => ({ key: r.status, label: STATUS_LABELS[r.status], value: r.count }))} />
    </ChartCard>
  );
}

export function ByCategory({ rows }: { rows: Charts["applications_by_category"] }) {
  return (
    <ChartCard
      title="Applications by job category"
      description="Category from the job title."
      table={{
        columns: ["Category", "Applications", "Submitted", "Responses", "Interviews"],
        rows: rows.map((r) => [r.label, r.total, r.submitted, r.responses, r.interviews]),
      }}
      empty={rows.length === 0 ? "No applications in this period." : undefined}
    >
      <BarList
        unit="applications"
        items={rows.map((r) => ({
          key: r.category,
          label: r.label,
          value: r.total,
          tooltip: `${r.submitted} submitted · ${r.responses} responses · ${r.interviews} interviews`,
        }))}
      />
    </ChartCard>
  );
}

export function TopTechnologies({ rows }: { rows: Charts["top_technologies"] }) {
  return (
    <ChartCard
      title="Most requested technologies"
      description="Number of active jobs that mention each skill."
      legend={
        <>
          <LegendItem swatch="chart-1" label={SKILL_STATUS_LABELS.have} />
          <LegendItem swatch="chart-muted" label="Not in your profile (or only related)" />
        </>
      }
      table={{
        columns: ["Skill", "Jobs", "Required in", "Your profile"],
        rows: rows.map((r) => [r.skill, r.jobs, r.required_jobs, SKILL_STATUS_LABELS[r.status]]),
      }}
      empty={rows.length === 0 ? "No analysed jobs yet." : undefined}
    >
      <BarList
        unit="jobs"
        items={rows.map((r) => ({
          key: r.skill,
          label: r.skill,
          value: r.jobs,
          emphasis: r.status === "have",
          tooltip: `${SKILL_STATUS_LABELS[r.status]} · required in ${r.required_jobs} of ${r.jobs}`,
        }))}
      />
    </ChartCard>
  );
}

export function JobsByLocation({ rows }: { rows: Charts["jobs_by_location"] }) {
  return (
    <ChartCard
      title="Active jobs by location"
      description="City from the posting; remote jobs without a city are grouped."
      table={{ columns: ["Location", "Jobs"], rows: rows.map((r) => [r.label, r.count]) }}
      empty={rows.length === 0 ? "No active jobs yet." : undefined}
    >
      <BarList unit="jobs" items={rows.map((r) => ({ key: r.label, label: r.label, value: r.count }))} />
    </ChartCard>
  );
}
