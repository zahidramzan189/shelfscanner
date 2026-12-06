"use client";

/**
 * Chart primitives. Palette validated with the dataviz validator (light surface, all checks pass):
 *   series 1 #1E9277 (green), series 2 #C08A17 (brass), series 3 #4F6FC4 (blue) — fixed order, never cycled.
 * Thin marks, 4px rounded bar ends, recessive grid, hover tooltips; single-series charts carry no legend.
 */
import { Bar, BarChart, CartesianGrid, Line, ComposedChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from "recharts";

export const SERIES = ["#1E9277", "#C08A17", "#4F6FC4"] as const;
const AXIS = { stroke: "#9AA0AA", fontSize: 12, tickLine: false, axisLine: false } as const;
const GRID = <CartesianGrid vertical={false} stroke="#E7E9E3" />;

function TipBox({ active, payload, label, unit, labelFormat }: { active?: boolean; payload?: { name: string; value: number; color: string }[]; label?: string; unit?: string; labelFormat?: (l: string) => string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-paper-200 bg-white px-3 py-2 text-xs shadow-panel">
      <p className="mb-1 font-medium text-ink">{labelFormat ? labelFormat(String(label)) : label}</p>
      {payload.map((p) => (
        <p key={p.name} className="flex items-center gap-2 text-charcoal">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color }} aria-hidden />
          {p.name}: <span className="font-medium">{p.value ?? "—"}{unit ?? ""}</span>
        </p>
      ))}
    </div>
  );
}

const shortDate = (d: string) => new Date(d + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" });

/** Daily counts aggregated into weeks so 90 days reads as ~13 bars rather than 90 slivers. */
export function WeeklyBars({ data, name, unit, height = 200 }: { data: { date: string; value: number }[]; name: string; unit?: string; height?: number }) {
  const weeks: { date: string; value: number }[] = [];
  data.forEach((d, i) => {
    if (i % 7 === 0) weeks.push({ date: d.date, value: 0 });
    weeks[weeks.length - 1].value += d.value;
  });
  return (
    <div style={{ height }} role="img" aria-label={`${name} per week, last ${weeks.length} weeks`}>
      <ResponsiveContainer>
        <BarChart data={weeks} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap={2}>
          {GRID}
          <XAxis dataKey="date" tickFormatter={shortDate} {...AXIS} minTickGap={24} />
          <YAxis allowDecimals={false} {...AXIS} width={44} />
          <Tooltip cursor={{ fill: "rgba(20,33,61,.05)" }} content={<TipBox unit={unit} labelFormat={(l) => `Week of ${shortDate(l)}`} />} />
          <Bar dataKey="value" name={name} fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function GenreBars({ data }: { data: { genre: string; count: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.count));
  return (
    <ul className="space-y-2.5" aria-label="Books in your library by genre">
      {data.map((d) => (
        <li key={d.genre} className="grid grid-cols-[minmax(90px,140px)_1fr_2rem] items-center gap-3 text-sm" title={`${d.genre}: ${d.count}`}>
          <span className="truncate text-charcoal">{d.genre}</span>
          <span className="h-2 rounded-r-[4px] bg-paper-200">
            <span className="block h-2 rounded-r-[4px]" style={{ width: `${(d.count / max) * 100}%`, background: SERIES[0] }} />
          </span>
          <span className="text-right tabular-nums text-charcoal-400">{d.count}</span>
        </li>
      ))}
    </ul>
  );
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function MonthlyGoalChart({ data, height = 220 }: { data: { month: number; completed: number; goal: number | null }[]; height?: number }) {
  const rows = data.map((d) => ({ ...d, label: MONTHS[d.month - 1] }));
  const hasGoals = rows.some((r) => r.goal != null);
  return (
    <div style={{ height }} role="img" aria-label="Books finished per month this year">
      <ResponsiveContainer>
        <ComposedChart data={rows} margin={{ top: 8, right: 4, bottom: 0, left: -18 }}>
          {GRID}
          <XAxis dataKey="label" {...AXIS} />
          <YAxis allowDecimals={false} {...AXIS} width={44} />
          <Tooltip cursor={{ fill: "rgba(20,33,61,.05)" }} content={<TipBox />} />
          {hasGoals && <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, color: "#24272E" }} />}
          <Bar dataKey="completed" name="Finished" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={24} />
          {hasGoals && <Line dataKey="goal" name="Monthly goal" stroke={SERIES[1]} strokeWidth={2} strokeDasharray="4 3" dot={{ r: 4, fill: SERIES[1], stroke: "#fff", strokeWidth: 2 }} connectNulls={false} />}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DailyBars({ data, name, height = 200, color = SERIES[0] }: { data: { date: string; value: number }[]; name: string; height?: number; color?: string }) {
  return (
    <div style={{ height }} role="img" aria-label={`${name} per day`}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap={1}>
          {GRID}
          <XAxis dataKey="date" tickFormatter={shortDate} {...AXIS} minTickGap={32} />
          <YAxis allowDecimals={false} {...AXIS} width={44} />
          <Tooltip cursor={{ fill: "rgba(20,33,61,.05)" }} content={<TipBox labelFormat={shortDate} />} />
          <Bar dataKey="value" name={name} fill={color} radius={[4, 4, 0, 0]} maxBarSize={14} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
