"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CheckCircle2, IndianRupee } from "lucide-react";

import type { GenericComparison } from "@/types/unkooda";

interface SavingsChartProps {
  comparisons: GenericComparison[];
  totalMonthlySavingsInr: number;
}

export function SavingsChart({
  comparisons,
  totalMonthlySavingsInr,
}: SavingsChartProps) {
  const annualSavings = Math.round(totalMonthlySavingsInr * 12);
  const totalBranded = comparisons.reduce(
    (sum, item) => sum + item.branded_monthly_inr,
    0
  );
  const overallPercent =
    totalBranded > 0
      ? Math.round((totalMonthlySavingsInr / totalBranded) * 1000) / 10
      : 0;

  const chartData = comparisons.map((c) => ({
    name: c.brand_name,
    Branded: c.branded_monthly_inr,
    "Jan Aushadhi": c.jan_aushadhi_monthly_inr,
    savingsPercent: c.savings_percent,
  }));

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Branded vs. Jan Aushadhi Generic Cost Comparison
          </h2>
          <p className="text-xs text-slate-500">
            Grounded against PMBJP generic rates &amp; CDSCO recall notices
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-right">
            <div className="text-[11px] font-medium text-emerald-800">
              Monthly Savings
            </div>
            <div className="flex items-center justify-end gap-0.5 text-lg font-bold tabular-nums text-emerald-900">
              <IndianRupee className="h-4 w-4" />
              {totalMonthlySavingsInr.toLocaleString("en-IN")}
              <span className="ml-1 text-xs font-semibold text-emerald-700">
                ({overallPercent}%)
              </span>
            </div>
          </div>
          <div className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-right">
            <div className="text-[11px] font-medium text-teal-800">
              Projected Annual Savings
            </div>
            <div className="flex items-center justify-end gap-0.5 text-lg font-bold tabular-nums text-teal-900">
              <IndianRupee className="h-4 w-4" />
              {annualSavings.toLocaleString("en-IN")}
            </div>
          </div>
        </div>
      </div>

      {chartData.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-500">
          Upload or select Sample 1 (Prescription) to inspect Jan Aushadhi savings.
        </div>
      ) : (
        <>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                margin={{ top: 10, right: 16, left: 0, bottom: 10 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 12, fill: "#334155" }}
                />
                <YAxis
                  tick={{ fontSize: 12, fill: "#334155" }}
                  tickFormatter={(v) => `₹${v}`}
                />
                <Tooltip
                  formatter={(value, name) => [
                    `₹${Number(value ?? 0).toFixed(0)} / month`,
                    String(name ?? ""),
                  ]}
                />
                <Legend />
                <Bar
                  dataKey="Branded"
                  fill="#94A3B8"
                  radius={[6, 6, 0, 0]}
                />
                <Bar
                  dataKey="Jan Aushadhi"
                  fill="#0D9488"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-5 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Prescribed Brand</th>
                  <th className="py-2 pr-3 font-semibold">
                    Jan Aushadhi Equivalent
                  </th>
                  <th className="py-2 pr-3 font-semibold tabular-nums">
                    Branded/mo
                  </th>
                  <th className="py-2 pr-3 font-semibold tabular-nums">
                    Generic/mo
                  </th>
                  <th className="py-2 pr-3 font-semibold tabular-nums">
                    Savings
                  </th>
                  <th className="py-2 font-semibold">CDSCO Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {comparisons.map((item) => (
                  <tr key={item.brand_name}>
                    <td className="py-2.5 pr-3 font-semibold text-slate-900">
                      {item.brand_name}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-700">
                      <div>{item.generic_name}</div>
                      {item.source_citation && (
                        <div className="text-[10px] text-slate-400">
                          {item.source_citation}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 pr-3 tabular-nums text-slate-600">
                      ₹{item.branded_monthly_inr.toFixed(0)}
                    </td>
                    <td className="py-2.5 pr-3 font-semibold tabular-nums text-teal-800">
                      ₹{item.jan_aushadhi_monthly_inr.toFixed(0)}
                    </td>
                    <td className="py-2.5 pr-3 font-bold tabular-nums text-emerald-700">
                      ₹{item.monthly_savings_inr.toFixed(0)} (
                      {item.savings_percent.toFixed(1)}%)
                    </td>
                    <td className="py-2.5">
                      {item.cdsco_recall_status === "CLEAR" ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 ring-1 ring-emerald-200">
                          <CheckCircle2 className="h-3 w-3" />
                          CLEAR
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-800 ring-1 ring-rose-200">
                          <AlertTriangle className="h-3 w-3" />
                          {item.cdsco_recall_status}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
