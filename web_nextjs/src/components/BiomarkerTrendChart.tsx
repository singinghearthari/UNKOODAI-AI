"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";

import type { BiomarkerTrend } from "@/types/unkooda";

interface BiomarkerTrendChartProps {
  trends: BiomarkerTrend[];
}

export function BiomarkerTrendChart({ trends }: BiomarkerTrendChartProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4">
        <h2 className="text-base font-semibold text-slate-900">
          Multi-Visit Lab Biomarker Trajectories
        </h2>
        <p className="text-xs text-slate-500">
          Longitudinal HbA1c, Lipid Profile, TSH &amp; CBC tracking with anomaly
          detection
        </p>
      </div>

      {trends.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-500">
          Upload or select Sample 2 (6-Month Lab Report) to visualize biomarker
          trends.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {trends.map((trend) => {
            const chartData = trend.points.map((pt) => ({
              date: pt.date,
              value: pt.value,
              status: pt.status,
            }));

            const strokeColor = trend.anomaly_flag
              ? "#DC2626"
              : trend.trend_direction === "IMPROVING"
                ? "#059669"
                : "#0D9488";

            return (
              <div
                key={trend.test_name}
                className={`rounded-xl border p-4 ${
                  trend.anomaly_flag
                    ? "border-rose-200 bg-rose-50/30"
                    : "border-slate-200 bg-slate-50/40"
                }`}
              >
                <div className="mb-2 flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-bold text-slate-900">
                        {trend.test_name}
                      </h3>
                      {trend.anomaly_flag && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-800">
                          <AlertTriangle className="h-3 w-3" />
                          ANOMALY
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-500">
                      Reference: {trend.reference_range}
                    </p>
                  </div>

                  <div className="text-right">
                    <div className="text-base font-bold tabular-nums text-slate-900">
                      {trend.latest_value} {trend.unit}
                    </div>
                    <div className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600">
                      {trend.delta_value > 0 ? (
                        <ArrowUpRight className="h-3 w-3 text-rose-600" />
                      ) : trend.delta_value < 0 ? (
                        <ArrowDownRight className="h-3 w-3 text-emerald-600" />
                      ) : (
                        <Minus className="h-3 w-3 text-slate-400" />
                      )}
                      {trend.delta_value > 0 ? "+" : ""}
                      {trend.delta_value} {trend.unit} ({trend.trend_direction})
                    </div>
                  </div>
                </div>

                <div className="h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={chartData}
                      margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis
                        dataKey="date"
                        tick={{ fontSize: 11, fill: "#475569" }}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: "#475569" }}
                        domain={["auto", "auto"]}
                      />
                      <Tooltip
                        formatter={(val) => [
                          `${Number(val ?? 0)} ${trend.unit}`,
                          trend.test_name,
                        ]}
                      />
                      <Line
                        type="monotone"
                        dataKey="value"
                        stroke={strokeColor}
                        strokeWidth={2.5}
                        dot={{ r: 4, fill: strokeColor }}
                        activeDot={{ r: 6 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                <p className="mt-2 text-xs text-slate-700">{trend.summary_en}</p>
                <p className="mt-0.5 text-xs text-teal-800">{trend.summary_ta}</p>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
