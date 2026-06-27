"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import {
  fetchLlmStatus,
  fetchOverview,
  sendQuestion,
  uploadDataset,
} from "@/lib/api";
import type {
  ActionCard,
  BusinessHealthStatus,
  BreakdownRow,
  ChatHistoryItem,
  LlmStatus,
  OpportunityItem,
  OverviewResponse,
  RoleView,
  SignalMetric,
  UploadReport,
  WeeklyFocusItem,
} from "@/lib/types";

const initialFilters = {
  region: "",
  channel: "",
  owner_role: "",
  store: "",
};

type Filters = typeof initialFilters;
type PerspectiveRole = "GM" | "SM" | "CA";
type NavStepKey = "entry" | SectionGroupKey;
type SectionGroupKey =
  | "brief"
  | "signals"
  | "opportunities"
  | "roles"
  | "performance"
  | "actions"
  | "details";

const navStepRegistry: Record<
  NavStepKey,
  {
    id: string;
    title: Record<PerspectiveRole, string>;
    helper: Record<PerspectiveRole, string>;
  }
> = {
  entry: {
    id: "step-entry",
    title: { GM: "上传数据", SM: "上传数据", CA: "上传数据" },
    helper: { GM: "导入经营表", SM: "导入经营表", CA: "导入经营表" },
  },
  brief: {
    id: "step-brief",
    title: { GM: "老板结论", SM: "管理简报", CA: "今日提醒" },
    helper: { GM: "先看结果", SM: "当前结论", CA: "一句话结论" },
  },
  signals: {
    id: "step-signals",
    title: { GM: "经营信号", SM: "执行信号", CA: "跟进信号" },
    helper: { GM: "风险预警", SM: "时效预警", CA: "备注异常" },
  },
  opportunities: {
    id: "step-opportunities",
    title: { GM: "重点机会", SM: "攻坚机会", CA: "优先客户" },
    helper: { GM: "优先跟进", SM: "门店待攻", CA: "今天先跟" },
  },
  roles: {
    id: "step-roles",
    title: { GM: "岗位视角", SM: "团队视角", CA: "顾问视角" },
    helper: { GM: "管理口径", SM: "团队关注", CA: "当前重点" },
  },
  performance: {
    id: "step-funnel",
    title: { GM: "漏斗表现", SM: "漏斗卡点", CA: "转化进度" },
    helper: { GM: "转化归因", SM: "各段转化", CA: "到店成交" },
  },
  actions: {
    id: "step-actions",
    title: { GM: "经营动作", SM: "团队动作", CA: "跟进动作" },
    helper: { GM: "本周先抓", SM: "管理动作", CA: "下一步推" },
  },
  details: {
    id: "step-details",
    title: { GM: "下钻拆解", SM: "门店拆解", CA: "客户筛选" },
    helper: { GM: "区域渠道", SM: "区域渠道", CA: "渠道门店" },
  },
};

const PANEL_SHELL =
  "rounded-[24px] border border-white/8 bg-[#0d1522]/88 backdrop-blur";
const PANEL_SUB =
  "rounded-[18px] border border-white/6 bg-white/[0.04]";
const PANEL_SUB_DARK =
  "rounded-[18px] border border-white/6 bg-black/18";
const EYEBROW =
  "text-[11px] uppercase tracking-[0.26em] text-slate-500";
const SECTION_TITLE = "mt-1.5 text-lg font-semibold text-white";

const roleSectionOrder: Record<PerspectiveRole, SectionGroupKey[]> = {
  GM: ["brief", "signals", "opportunities", "performance", "actions", "details"],
  SM: ["signals", "performance", "actions", "details", "opportunities"],
  CA: ["opportunities", "roles", "actions", "performance"],
};

const roleExperience: Record<
  PerspectiveRole,
  {
    tabHint: string;
    topline: string;
    greeting: string;
    placeholder: string;
    helper: string;
    launcherLabel: string;
    emptyState: string;
  }
> = {
  GM: {
    tabHint: "看结果、风险、资源优先级",
    topline: "老板先看结论，再决定资源投放。",
    greeting: "你好，总经理，有什么需要帮助的吗？",
    placeholder: "直接问：本周老板先抓什么？最大风险在哪？哪些机会最值钱？",
    helper: "我会优先给你结果、风险、机会和下一步动作，不会只报数。",
    launcherLabel: "总经理经营 Agent",
    emptyState: "从老板视角提问，我会直接给出经营结论和下一步建议。",
  },
  SM: {
    tabHint: "看漏斗、执行、门店差异",
    topline: "销售经理先看过程卡点，再安排团队动作。",
    greeting: "你好，销售经理，有什么需要帮助的吗？",
    placeholder: "直接问：漏斗卡点在哪？哪个店最该复盘？团队先抓哪一段？",
    helper: "我会优先定位漏斗瓶颈、门店差异和团队执行问题。",
    launcherLabel: "销售管理 Agent",
    emptyState: "从销售经理视角提问，我会优先回答漏斗、门店和执行问题。",
  },
  CA: {
    tabHint: "看机会、推进节奏、备注信号",
    topline: "销售顾问先看今天最该跟进的机会。",
    greeting: "你好，销售顾问，有什么需要帮助的吗？",
    placeholder: "直接问：我先跟哪批客户？哪些备注值得追？下一句怎么推进？",
    helper: "我会优先帮你找高意向客户、备注信号和成交推进动作。",
    launcherLabel: "成交推进 Agent",
    emptyState: "从销售顾问视角提问，我会优先告诉你该跟谁、怎么跟。",
  },
};

const roleIdentity: Record<
  PerspectiveRole,
  {
    short: string;
    full: string;
    combined: string;
  }
> = {
  GM: { short: "GM", full: "总经理", combined: "GM 总经理" },
  SM: { short: "SM", full: "销售经理", combined: "SM 销售经理" },
  CA: { short: "CA", full: "销售顾问", combined: "CA 销售顾问" },
};

function getRoleDisplay(role: PerspectiveRole, variant: "short" | "full" | "combined" = "combined") {
  return roleIdentity[role][variant];
}

function safeNumber(value: unknown, fallback = 0) {
  const normalized = typeof value === "number" ? value : Number(value);
  return Number.isFinite(normalized) ? normalized : fallback;
}

function formatPct(value: number | null | undefined) {
  return `${(safeNumber(value) * 100).toFixed(1)}%`;
}

function formatDelta(value: number | null | undefined) {
  const normalized = safeNumber(value);
  const prefix = normalized > 0 ? "+" : "";
  return `${prefix}${(normalized * 100).toFixed(1)} pct`;
}

function getDeltaTone(value: number) {
  if (value > 0) return "text-emerald-300";
  if (value < 0) return "text-rose-300";
  return "text-slate-300";
}

function formatScore(value: number | null | undefined) {
  return safeNumber(value).toFixed(2);
}

function formatBusinessValue(
  value: number | null | undefined,
  unit: "rate" | "count" | "currency",
) {
  if (unit === "rate") return formatPct(value);
  if (unit === "currency") return `¥${safeNumber(value).toFixed(0)}`;
  return `${Math.round(safeNumber(value))}`;
}

function getPriorityTone(priority: ActionCard["priority"]) {
  if (priority === "P1") {
    return "border-rose-300/20 bg-rose-300/10 text-rose-100";
  }
  if (priority === "P2") {
    return "border-amber-300/20 bg-amber-300/10 text-amber-100";
  }
  return "border-cyan-300/20 bg-cyan-300/10 text-cyan-100";
}

function getHealthTone(status: BusinessHealthStatus) {
  if (status === "good") {
    return "border-emerald-300/20 bg-emerald-300/10 text-emerald-100";
  }
  if (status === "watch") {
    return "border-amber-300/20 bg-amber-300/10 text-amber-100";
  }
  return "border-rose-300/20 bg-rose-300/10 text-rose-100";
}

function getOpportunityTone(priority: OpportunityItem["priority"]) {
  return getPriorityTone(priority);
}

function MetricCard({
  label,
  value,
  accent,
  helper,
}: {
  label: string;
  value: string;
  accent: string;
  helper: string;
}) {
  return (
    <div className={`${PANEL_SUB} p-4`}>
      <div className="mb-3 flex items-center justify-between gap-3">
        <p className={EYEBROW}>{label}</p>
        <div
          className="h-1.5 w-10 rounded-full"
          style={{ background: accent }}
        />
      </div>
      <p className="text-2xl font-semibold leading-none text-white">{value}</p>
      <p className="mt-2 text-[11px] leading-5 text-slate-400">{helper}</p>
    </div>
  );
}

function BreakdownTable({
  title,
  rows,
}: {
  title: string;
  rows: BreakdownRow[];
}) {
  return (
    <div className={`${PANEL_SHELL} p-4`}>
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-base font-semibold text-white">{title}</h3>
        <span className={EYEBROW}>转化</span>
      </div>
      <div className="space-y-3">
        {rows.length === 0 ? (
          <p className="text-sm text-slate-400">暂无数据</p>
        ) : (
          rows.map((row) => (
            <div
              key={`${title}-${row.dimension}`}
              className={`${PANEL_SUB_DARK} grid grid-cols-[1.3fr_repeat(3,minmax(0,0.9fr))] items-center gap-3 px-4 py-3 text-sm`}
            >
              <div>
                <p className="font-medium text-white">{row.dimension}</p>
                <p className="text-[11px] text-slate-500">
                  净有效线索 {row.net_valid_leads}
                </p>
              </div>
              <div className="text-slate-300">
                <p className="text-[11px] text-slate-500">24H接通</p>
                <p>{formatPct(row.connect_24h_rate)}</p>
              </div>
              <div className="text-slate-300">
                <p className="text-[11px] text-slate-500">到店率</p>
                <p>{formatPct(row.visit_rate)}</p>
              </div>
              <div className="text-slate-300">
                <p className="text-[11px] text-slate-500">成交率</p>
                <p>{formatPct(row.deal_rate)}</p>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function UploadReadinessContent({ report }: { report: UploadReport }) {
  return (
    <>
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className={EYEBROW}>数据适配报告</p>
        </div>
        <div
          className={`rounded-full px-3 py-1 text-[11px] uppercase tracking-[0.22em] ${
            report.can_import
              ? "border border-emerald-300/25 bg-emerald-300/10 text-emerald-100"
              : "border border-amber-300/25 bg-amber-300/10 text-amber-100"
          }`}
        >
          {report.can_import ? "可分析" : "待补字段"}
        </div>
      </div>

      <div className="mt-4 grid gap-3 xl:grid-cols-2">
        <div className={`${PANEL_SUB_DARK} p-4`}>
          <p className={EYEBROW}>已识别字段</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {report.mapped_fields.map((field) => (
              <span
                key={field.standard_field}
                className="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-3 py-1 text-[11px] text-cyan-100"
              >
                {field.standard_label} ← {field.source_column}
              </span>
            ))}
          </div>
        </div>

        <div className={`${PANEL_SUB_DARK} p-4`}>
          <p className={EYEBROW}>缺失字段</p>
          <div className="mt-3 space-y-2 text-sm text-slate-300">
            <p>
              必填：
              {report.missing_required_fields.length > 0
                ? report.missing_required_fields.map((item) => item.label).join("、")
                : "无"}
            </p>
            <p>
              可选：
              {report.missing_optional_fields.length > 0
                ? report.missing_optional_fields
                    .slice(0, 6)
                    .map((item) => item.label)
                    .join("、")
                : "无"}
            </p>
          </div>
        </div>
      </div>

      <div className="mt-3 grid gap-3 xl:grid-cols-[1.1fr_0.9fr]">
        <div className={`${PANEL_SUB_DARK} p-4`}>
          <p className={EYEBROW}>指标可计算性</p>
          <div className="mt-3 grid gap-2">
            {report.metric_availability.map((metric) => (
              <div
                key={metric.metric}
                className="flex items-start justify-between gap-3 rounded-xl border border-white/6 bg-white/3 px-3 py-2 text-sm"
              >
                <div>
                  <p className="text-slate-100">{metric.label}</p>
                  {!metric.ready ? (
                    <p className="mt-1 text-xs text-slate-500">
                      缺少：{metric.missing_fields.join("、")}
                    </p>
                  ) : null}
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs ${
                    metric.ready
                      ? "bg-emerald-300/10 text-emerald-200"
                      : "bg-amber-300/10 text-amber-200"
                  }`}
                >
                  {metric.ready ? "可算" : "缺字段"}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className={`${PANEL_SUB_DARK} p-4`}>
          <p className={EYEBROW}>导入建议</p>
          <ul className="mt-3 space-y-2 text-sm leading-6 text-slate-200">
            {report.recommended_actions.map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
          {report.unmapped_columns.length > 0 ? (
            <div className="mt-4 rounded-xl border border-white/6 bg-white/3 px-3 py-3">
              <p className="text-[11px] text-slate-500">未识别原始列</p>
              <p className="mt-2 text-sm text-slate-300">
                {report.unmapped_columns.slice(0, 8).join("、")}
              </p>
            </div>
          ) : null}
        </div>
      </div>

      {report.warnings.length > 0 ? (
        <div className="mt-3 rounded-2xl border border-amber-300/20 bg-amber-300/8 p-4">
          <p className="text-[11px] uppercase tracking-[0.24em] text-amber-100/80">
            上传警告
          </p>
          <ul className="mt-3 space-y-2 text-sm leading-6 text-slate-100">
            {report.warnings.map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </>
  );
}

function UploadReadinessDialog({
  open,
  report,
  onClose,
}: {
  open: boolean;
  report: UploadReport | null;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!open) return;

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#020817]/72 px-4 backdrop-blur-sm">
      <button
        type="button"
        aria-label="关闭数据可用性弹窗"
        className="absolute inset-0 cursor-default"
        onClick={onClose}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="数据可用性"
        className={`${PANEL_SHELL} relative z-10 max-h-[86vh] w-full max-w-[1120px] overflow-y-auto p-5 shadow-[0_28px_100px_rgba(2,8,23,0.58)]`}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-[11px] uppercase tracking-[0.28em] text-cyan-300/75">
              Data Readiness
            </p>
            <h2 className="mt-2 text-2xl font-semibold text-white">数据可用情况</h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">
              这里专门看上传质量，不打断老板主界面。重点回答三件事：当前能不能分析、还缺什么字段、补完后能多看哪些经营指标。
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-2 text-xs text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
          >
            关闭
          </button>
        </div>

        <div className="mt-5">
          {report ? (
            <UploadReadinessContent report={report} />
          ) : (
            <div className={`${PANEL_SUB_DARK} p-5`}>
              <div className="flex items-center justify-between gap-3">
                <p className={EYEBROW}>等待上传</p>
                <span className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-slate-300">
                  暂无报告
                </span>
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                <div className={`${PANEL_SUB} p-4`}>
                  <p className="text-sm font-medium text-white">上传后这里会自动检查</p>
                  <ul className="mt-3 space-y-2 text-sm leading-6 text-slate-400">
                    <li>• 识别了哪些原始列</li>
                    <li>• 缺少哪些必填字段和可选字段</li>
                    <li>• 当前哪些经营指标可计算</li>
                    <li>• 对缺失字段给出补数建议</li>
                  </ul>
                </div>
                <div className={`${PANEL_SUB} p-4`}>
                  <p className="text-sm font-medium text-white">优先保证这些核心字段</p>
                  <p className="mt-3 text-sm leading-6 text-slate-400">
                    建议至少包含线索创建时间、区域、门店、渠道、负责人、岗位、首次接通时间、首次到店时间、成交时间。这样老板最关心的漏斗和经营结论就能稳定产出。
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function TrendTimeline({ overview }: { overview: OverviewResponse | null }) {
  const rows = overview?.trend ?? [];
  const comparison = overview?.period_comparison;
  const maxLeads = Math.max(...rows.map((row) => row.net_valid_leads), 1);

  return (
    <section className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className={`${PANEL_SHELL} p-4`}>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className={EYEBROW}>时间趋势</p>
            <h2 className={SECTION_TITLE}>最近 7 天</h2>
          </div>
        </div>
        <div className="mt-4">
          {rows.length === 0 ? (
            <div className={`${PANEL_SUB} px-4 py-10 text-center text-sm text-slate-400`}>
              暂无可展示的时间趋势数据
            </div>
          ) : (
            <div className="grid auto-cols-[112px] grid-flow-col gap-3 overflow-x-auto pb-1">
              {rows.map((row) => (
                <div
                  key={row.date}
                  className={`${PANEL_SUB} min-w-[112px] p-3`}
                >
                  <div className="flex h-28 items-end justify-center rounded-[14px] bg-slate-950/70 px-2 py-3">
                    <div className="flex h-full w-full items-end justify-center">
                      <div
                        className="w-full rounded-t-[14px] bg-gradient-to-t from-cyan-500 to-blue-400 shadow-[0_14px_40px_rgba(34,211,238,0.28)]"
                        style={{
                          height: `${Math.max(
                            16,
                            (row.net_valid_leads / maxLeads) * 100,
                          )}%`,
                        }}
                      />
                    </div>
                  </div>
                  <p className="mt-3 text-sm font-medium text-white">{row.label}</p>
                  <div className="mt-2 space-y-1 text-[11px] leading-5 text-slate-400">
                    <p>净有效 {row.net_valid_leads}</p>
                    <p>成交率 {formatPct(row.deal_rate)}</p>
                    <p>到店率 {formatPct(row.visit_rate)}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className={`${PANEL_SHELL} p-4`}>
        <p className={EYEBROW}>环比观察</p>
        <h2 className={SECTION_TITLE}>本期 vs 上期</h2>
        <div className={`mt-4 ${PANEL_SUB_DARK} px-4 py-3 text-sm text-slate-300`}>
          <p>当前周期：{comparison?.current_label || "--"}</p>
          <p className="mt-1 text-[11px] text-slate-500">
            对比周期：{comparison?.previous_label || "--"}
          </p>
        </div>
        <div className="mt-3 space-y-3">
          {[
            {
              label: "成交率",
              current: comparison?.current_metrics.deal_rate ?? 0,
              previous: comparison?.previous_metrics.deal_rate ?? 0,
              delta: comparison?.deltas.deal_rate ?? 0,
            },
            {
              label: "到店率",
              current: comparison?.current_metrics.visit_rate ?? 0,
              previous: comparison?.previous_metrics.visit_rate ?? 0,
              delta: comparison?.deltas.visit_rate ?? 0,
            },
            {
              label: "24H接通率",
              current: comparison?.current_metrics.connect_24h_rate ?? 0,
              previous: comparison?.previous_metrics.connect_24h_rate ?? 0,
              delta: comparison?.deltas.connect_24h_rate ?? 0,
            },
          ].map((item) => (
            <div
              key={item.label}
              className={`${PANEL_SUB} px-4 py-3`}
            >
              <div className="flex items-center justify-between gap-3">
                <p className="text-sm text-slate-300">{item.label}</p>
                <p className={`text-sm font-medium ${getDeltaTone(item.delta)}`}>
                  {formatDelta(item.delta)}
                </p>
              </div>
              <div className="mt-2 flex items-end justify-between gap-4">
                <div>
                  <p className="text-xs text-slate-500">本期</p>
                  <p className="text-lg font-semibold text-white">
                    {formatPct(item.current)}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-500">上期</p>
                  <p className="text-sm text-slate-300">
                    {formatPct(item.previous)}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function FunnelPanel({ overview }: { overview: OverviewResponse | null }) {
  const funnel = overview?.funnel;
  const stages = funnel?.stages ?? [];

  return (
    <section className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px] xl:items-stretch">
      <div className={`${PANEL_SHELL} p-4 xl:flex xl:h-full xl:flex-col`}>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className={EYEBROW}>经营漏斗</p>
            <h2 className={SECTION_TITLE}>线索到成交</h2>
          </div>
          <p className="text-xs text-slate-500">
            穿透链路
          </p>
        </div>
        <div className="mt-4 space-y-3 xl:flex-1">
          {stages.length === 0 ? (
            <div className={`${PANEL_SUB} px-4 py-10 text-center text-sm text-slate-400`}>
              暂无漏斗数据
            </div>
          ) : (
            stages.map((stage, index) => (
              <div
                key={stage.key}
                className={`${PANEL_SUB} p-3.5`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="text-[11px] uppercase tracking-[0.24em] text-slate-400">
                      Stage {index + 1}
                    </p>
                    <div className="mt-1.5 flex items-center gap-3">
                      <p className="shrink-0 text-base font-semibold text-white">
                        {stage.label}
                      </p>
                      <div className="min-w-0 flex-1">
                        <div className="h-2 overflow-hidden rounded-full bg-slate-900/80">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-cyan-500 via-blue-400 to-violet-400"
                            style={{ width: `${Math.max(stage.rate_to_base * 100, 6)}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="text-xl font-semibold text-white">
                      {stage.count}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      基线占比 {formatPct(stage.rate_to_base)}
                    </p>
                  </div>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-400">
                  <span>上一阶段转化 {formatPct(stage.rate_to_previous)}</span>
                  <span>阶段流失 {stage.drop_count}</span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="space-y-4 xl:flex xl:h-full xl:flex-col">
        <div className={`${PANEL_SHELL} p-4`}>
          <p className={EYEBROW}>主要卡点</p>
          <h2 className={SECTION_TITLE}>优先排查链路</h2>
          <div className="mt-4 rounded-[18px] border border-amber-300/15 bg-amber-300/8 p-4">
            <p className="text-[11px] uppercase tracking-[0.24em] text-amber-100/80">
              最大流失段
            </p>
            <p className="mt-3 text-lg font-semibold text-white">
              {funnel?.bottleneck.from_stage || "--"} →{" "}
              {funnel?.bottleneck.to_stage || "--"}
            </p>
            <p className="mt-3 text-sm leading-6 text-slate-200">
              {funnel?.bottleneck.message || "等待分析结果"}
            </p>
            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded-2xl border border-white/8 bg-black/18 px-4 py-3">
                <p className="text-xs text-slate-500">流失数量</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {funnel?.bottleneck.lost_count ?? 0}
                </p>
              </div>
              <div className="rounded-2xl border border-white/8 bg-black/18 px-4 py-3">
                <p className="text-xs text-slate-500">流失率</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {formatPct(funnel?.bottleneck.drop_rate ?? 0)}
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className={`${PANEL_SHELL} p-4 xl:flex xl:flex-1 xl:flex-col`}>
          <p className={EYEBROW}>结果分支</p>
          <div className="mt-4 grid gap-3 xl:flex-1 xl:grid-rows-2">
            <div className="rounded-2xl border border-emerald-300/12 bg-emerald-300/8 px-4 py-4 xl:flex xl:flex-col xl:justify-center">
              <p className="text-xs uppercase tracking-[0.24em] text-emerald-100/80">
                成交
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">
                {funnel?.outcomes.deal_count ?? 0}
              </p>
              <p className="mt-1 text-sm text-slate-300">
                净有效线索成交率 {formatPct(funnel?.outcomes.deal_rate ?? 0)}
              </p>
            </div>
            <div className="rounded-2xl border border-rose-300/12 bg-rose-300/8 px-4 py-4 xl:flex xl:flex-col xl:justify-center">
              <p className="text-xs uppercase tracking-[0.24em] text-rose-100/80">
                战败
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">
                {funnel?.outcomes.loss_count ?? 0}
              </p>
              <p className="mt-1 text-sm text-slate-300">
                净有效线索战败率 {formatPct(funnel?.outcomes.loss_rate ?? 0)}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function AttributionPanel({ overview }: { overview: OverviewResponse | null }) {
  const attribution = overview?.attribution;
  const topIssues = attribution?.top_issues ?? [];
  const dimensionKeys = [
    "region",
    "channel",
    "store",
    "owner_role",
  ] as const;

  return (
    <section className="mt-4 grid gap-4 xl:grid-cols-[1.05fr_0.95fr]">
      <div className={`${PANEL_SHELL} p-4`}>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className={EYEBROW}>多维归因</p>
            <h2 className={SECTION_TITLE}>问题贡献榜</h2>
          </div>
        </div>

        <div className="mt-4 rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-4 text-sm leading-6 text-slate-200">
          {attribution?.summary || "等待归因结果。"}
        </div>

        <div className="mt-4 space-y-3">
          {topIssues.length === 0 ? (
            <div className="rounded-2xl border border-white/8 bg-white/4 px-4 py-10 text-center text-sm text-slate-400">
              当前没有明显的维度拖累项
            </div>
          ) : (
            topIssues.map((issue, index) => (
              <div
                key={`${issue.dimension}-${issue.segment}-${index}`}
                className={`${PANEL_SUB} p-4`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                      No.{index + 1} {issue.dimension_label}
                    </p>
                    <p className="mt-2 text-lg font-semibold text-white">
                      {issue.segment}
                    </p>
                    <p className="mt-2 text-sm leading-6 text-slate-300">
                      {issue.summary}
                    </p>
                  </div>
                  <div className="min-w-24 rounded-2xl border border-rose-300/12 bg-rose-300/8 px-3 py-3 text-right">
                    <p className="text-xs text-rose-100/80">贡献分</p>
                    <p className="mt-1 text-xl font-semibold text-white">
                      {formatScore(issue.contribution_score)}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      {issue.primary_issue}
                    </p>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="grid gap-3">
        {dimensionKeys.map((dimensionKey) => {
          const payload = attribution?.dimensions[dimensionKey];
          const weakest = payload?.weakest_segment;

          return (
            <div
              key={dimensionKey}
              className={`${PANEL_SHELL} p-4`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className={EYEBROW}>
                    {payload?.label || "--"}
                  </p>
                  <h3 className="mt-2 text-lg font-semibold text-white">
                    {weakest?.segment || "暂无对象"}
                  </h3>
                </div>
                <div className="rounded-full border border-white/8 px-3 py-1 text-xs text-slate-300">
                  {weakest?.primary_issue || "待分析"}
                </div>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-2xl border border-white/8 bg-black/18 px-3 py-3">
                  <p className="text-xs text-slate-500">净有效线索</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {weakest?.net_valid_leads ?? 0}
                  </p>
                </div>
                <div className="rounded-2xl border border-white/8 bg-black/18 px-3 py-3">
                  <p className="text-xs text-slate-500">贡献分</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {formatScore(weakest?.contribution_score ?? 0)}
                  </p>
                </div>
                <div className="rounded-2xl border border-white/8 bg-black/18 px-3 py-3">
                  <p className="text-xs text-slate-500">成交率</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {formatPct(weakest?.deal_rate ?? 0)}
                  </p>
                </div>
                <div className="rounded-2xl border border-white/8 bg-black/18 px-3 py-3">
                  <p className="text-xs text-slate-500">到店率</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {formatPct(weakest?.visit_rate ?? 0)}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function QualitativePanel({ overview }: { overview: OverviewResponse | null }) {
  const qualitative = overview?.qualitative;

  return (
    <section className="mt-4 grid gap-3 xl:grid-cols-[1.1fr_0.9fr]">
      <div className={`${PANEL_SHELL} p-4`}>
        <p className={EYEBROW}>备注与补充洞察</p>
        <h2 className={SECTION_TITLE}>跟进备注重点</h2>
        <div className="mt-3 rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-3 text-sm leading-6 text-slate-200">
          {qualitative?.summary || "当前没有备注或其他收入相关洞察。"}
        </div>
        <div className="mt-3 grid gap-3 md:grid-cols-3">
          <div className={`${PANEL_SUB} px-4 py-3`}>
            <p className="text-[11px] text-slate-500">其他收入总额</p>
            <p className="mt-1 text-xl font-semibold text-white">
              {formatBusinessValue(qualitative?.supplemental_revenue_total, "currency")}
            </p>
          </div>
          <div className={`${PANEL_SUB} px-4 py-3`}>
            <p className="text-[11px] text-slate-500">产生其他收入线索</p>
            <p className="mt-1 text-xl font-semibold text-white">
              {qualitative?.supplemental_revenue_lead_count ?? 0}
            </p>
          </div>
          <div className={`${PANEL_SUB} px-4 py-3`}>
            <p className="text-[11px] text-slate-500">未成交但有收入</p>
            <p className="mt-1 text-xl font-semibold text-white">
              {qualitative?.non_deal_revenue_lead_count ?? 0}
            </p>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {(qualitative?.note_signals ?? []).length === 0 ? (
            <p className="text-sm text-slate-400">暂无备注信号</p>
          ) : (
            qualitative?.note_signals.map((signal) => (
              <span
                key={signal.label}
                className="rounded-full border border-cyan-300/18 bg-cyan-300/10 px-3 py-1.5 text-[12px] text-cyan-100"
              >
                {signal.label} · {signal.count}
              </span>
            ))
          )}
        </div>
      </div>

      <div className={`${PANEL_SHELL} p-4`}>
        <p className={EYEBROW}>其他收入来源</p>
        <h2 className={SECTION_TITLE}>补充价值来源</h2>
        <div className="mt-3 space-y-2.5">
          {(qualitative?.top_revenue_types ?? []).length === 0 ? (
            <p className="text-sm text-slate-400">暂无补充收入来源</p>
          ) : (
            qualitative?.top_revenue_types.slice(0, 4).map((item) => (
              <div
                key={item.supplemental_revenue_type}
                className={`${PANEL_SUB_DARK} flex items-center justify-between gap-4 px-4 py-3`}
              >
                <div>
                  <p className="text-sm font-medium text-white">
                    {item.supplemental_revenue_type}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    相关线索 {item.lead_count} 条
                  </p>
                </div>
                <p className="text-sm font-medium text-cyan-100">
                  {formatBusinessValue(item.amount, "currency")}
                </p>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}

function RolePerspectivePanel({
  overview,
  selectedRole,
}: {
  overview: OverviewResponse | null;
  selectedRole: PerspectiveRole;
}) {
  const roleView: RoleView | null =
    overview?.role_views?.roles?.[selectedRole] ?? null;

  return (
    <section className={`mt-4 ${PANEL_SHELL} p-4`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className={EYEBROW}>角色经营视角</p>
          <h2 className={SECTION_TITLE}>
            {getRoleDisplay(selectedRole)} 当前该看什么
          </h2>
        </div>
        <div className="rounded-full border border-cyan-300/16 bg-cyan-300/8 px-4 py-2 text-sm text-cyan-100">
          {roleView?.audience_label || getRoleDisplay(selectedRole, "full")}
        </div>
      </div>

      <div className="mt-3 grid gap-3 xl:grid-cols-[1.1fr_0.9fr]">
        <div className={`${PANEL_SUB} p-4`}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-[11px] uppercase tracking-[0.22em] text-slate-500">
                {roleView?.audience_label || "角色视角"}
              </p>
              <h3 className="mt-2 text-lg font-semibold text-white">
                {roleView?.summary || "加载后生成角色化结论。"}
              </h3>
            </div>
            <div className="rounded-full border border-white/8 px-3 py-1 text-xs text-slate-300">
              {getRoleDisplay(selectedRole)}
            </div>
          </div>
          <div className="mt-3 rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-3 text-sm leading-6 text-slate-200">
            {roleView?.key_message || "等待经营视角结论。"}
          </div>
          <div className="mt-3 space-y-2">
            {(roleView?.watch_items ?? ["系统会根据角色自动生成关注点。"]).map(
              (item) => (
                <div
                  key={item}
                  className="rounded-2xl border border-white/8 bg-black/18 px-4 py-2.5 text-sm leading-6 text-slate-200"
                >
                  {item}
                </div>
              ),
            )}
          </div>
        </div>

        <div className="grid gap-4">
          <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-1">
            {(roleView?.focus_metrics ?? []).slice(0, 3).map((item) => (
              <div
                key={`${selectedRole}-${item.label}`}
                className={`${PANEL_SUB} p-4`}
              >
                <p className="text-[11px] uppercase tracking-[0.22em] text-slate-500">
                  {item.label}
                </p>
                <p className="mt-2 text-2xl font-semibold text-white">
                  {formatBusinessValue(item.value, item.unit)}
                </p>
                <p className="mt-1 text-[11px] leading-5 text-slate-400">{item.helper}</p>
              </div>
            ))}
          </div>

          <div className={`${PANEL_SUB} p-4`}>
            <p className="text-[11px] uppercase tracking-[0.22em] text-slate-500">
              推荐追问
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(roleView?.recommended_questions ?? []).slice(0, 4).map((item) => (
                <span
                  key={item}
                  className="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-3 py-1.5 text-[12px] text-cyan-100"
                >
                  {item}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function ExecutiveBriefPanel({ overview }: { overview: OverviewResponse | null }) {
  const brief = overview?.executive_brief;

  return (
    <section className={`mt-4 ${PANEL_SHELL} p-4`}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={EYEBROW}>老板一句话</p>
          <h2 className="mt-1.5 text-lg font-semibold text-white">
            {brief?.headline || "等待经营简报生成"}
          </h2>
        </div>
      </div>

      <div className="mt-4 grid gap-3 xl:grid-cols-[1.15fr_0.85fr]">
        <div className={`${PANEL_SUB} p-4 text-sm leading-6 text-slate-200`}>
          {brief?.summary || "系统会结合指标、归因和机会池生成老板视角简报。"}
        </div>
        <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-1">
          <div className="rounded-[18px] border border-rose-300/12 bg-rose-300/8 p-4">
            <p className="text-[11px] uppercase tracking-[0.24em] text-rose-100/80">
              当前风险
            </p>
            <p className="mt-2 text-sm leading-6 text-white">
              {brief?.top_risk || "暂无明显风险"}
            </p>
          </div>
          <div className="rounded-[18px] border border-emerald-300/12 bg-emerald-300/8 p-4">
            <p className="text-[11px] uppercase tracking-[0.24em] text-emerald-100/80">
              当前机会
            </p>
            <p className="mt-2 text-sm leading-6 text-white">
              {brief?.top_opportunity || "暂无明显机会"}
            </p>
          </div>
          <div className="rounded-[18px] border border-cyan-200/12 bg-cyan-200/8 p-4">
            <p className="text-[11px] uppercase tracking-[0.24em] text-cyan-100/80">
              下一步
            </p>
            <p className="mt-2 text-sm leading-6 text-white">
              {brief?.next_step || "等待建议生成"}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

function SignalPanel({ overview }: { overview: OverviewResponse | null }) {
  const signals: SignalMetric[] = (overview?.signals ?? []).slice(0, 5);

  return (
    <section className="mt-4">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={EYEBROW}>经营信号灯</p>
          <h2 className={SECTION_TITLE}>关键指标</h2>
        </div>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-2 2xl:grid-cols-5">
        {signals.map((item) => (
          <div
            key={item.key}
            className={`${PANEL_SHELL} p-4`}
          >
            <div className="flex items-start justify-between gap-3">
              <p className="text-sm font-medium text-white">{item.label}</p>
              <div
                className={`rounded-full border px-2.5 py-1 text-[11px] ${getHealthTone(item.status)}`}
              >
                {item.status === "good"
                  ? "达标"
                  : item.status === "watch"
                    ? "预警"
                    : "风险"}
              </div>
            </div>
            <p className="mt-3 text-xl font-semibold text-white">
              {formatBusinessValue(item.current_value, item.unit)}
            </p>
            <p className="mt-1 text-[11px] text-slate-400">
              目标 {formatBusinessValue(item.target_value, item.unit)}
            </p>
            <p className="mt-2 text-[11px] text-cyan-100">{item.gap_text}</p>
            <p className="mt-2 text-[11px] leading-5 text-slate-400">{item.summary}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function OpportunityPoolPanel({ overview }: { overview: OverviewResponse | null }) {
  const opportunities: OpportunityItem[] = (overview?.opportunities ?? []).slice(0, 4);

  return (
    <section className={`mt-4 ${PANEL_SHELL} p-4`}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={EYEBROW}>重点机会池</p>
          <h2 className={SECTION_TITLE}>最值得先抓的机会</h2>
        </div>
      </div>

      <div className="mt-4 grid gap-3 xl:grid-cols-2">
        {opportunities.map((item) => (
          <div
            key={item.key}
            className={`${PANEL_SUB_DARK} p-4`}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                  {item.label}
                </p>
                <p className="mt-2 text-xl font-semibold text-white">{item.count}</p>
              </div>
              <div
                className={`rounded-full border px-2.5 py-1 text-[11px] uppercase tracking-[0.24em] ${getOpportunityTone(item.priority)}`}
              >
                {item.priority}
              </div>
            </div>
            <p className="mt-3 text-sm leading-6 text-slate-300">{item.summary}</p>
            <div className="mt-3 rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-3 text-sm leading-6 text-cyan-50">
              下一步：{item.next_step}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function ActionCardsPanel({
  overview,
  selectedRole,
}: {
  overview: OverviewResponse | null;
  selectedRole: PerspectiveRole;
}) {
  const allCards: ActionCard[] = overview?.action_cards ?? [];
  const cards =
    selectedRole === "GM"
      ? allCards.slice(0, 3)
      : allCards.filter((card) => card.owner_role === selectedRole).slice(0, 3);
  const visibleCards = cards.length > 0 ? cards : allCards.slice(0, 3);

  return (
    <section className="mt-4">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={EYEBROW}>
            建议动作卡
          </p>
          <h2 className={SECTION_TITLE}>
            当前最该推进的动作
          </h2>
        </div>
      </div>

      <div className="mt-3 grid gap-3">
        {visibleCards.length === 0 ? (
          <div className={`${PANEL_SUB} px-4 py-10 text-center text-sm text-slate-400`}>
            暂无动作卡
          </div>
        ) : (
          visibleCards.map((card) => (
            <div
              key={card.id}
              className={`${PANEL_SHELL} p-4`}
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full border px-2.5 py-1 text-[11px] uppercase tracking-[0.22em] ${getPriorityTone(card.priority)}`}
                    >
                      {card.priority}
                    </span>
                    <span className="text-[11px] uppercase tracking-[0.2em] text-slate-500">
                      {card.owner_label}
                    </span>
                  </div>
                  <h3 className="mt-2 text-base font-semibold text-white">
                    {card.title}
                  </h3>
                  <p className="mt-1 text-sm leading-6 text-slate-300">
                    {card.reason}
                  </p>
                </div>
                <div className="rounded-2xl border border-white/8 bg-black/18 px-3 py-2 text-right">
                  <p className="text-[11px] text-slate-500">{card.target_metric}</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {formatBusinessValue(card.current_value, card.unit)}
                  </p>
                </div>
              </div>

              <div className="mt-3 grid gap-3 md:grid-cols-[180px_minmax(0,1fr)_180px]">
                <div className={`${PANEL_SUB_DARK} px-4 py-3`}>
                  <p className="text-[11px] text-slate-500">目标值</p>
                  <p className="mt-1 text-lg font-semibold text-cyan-100">
                    {formatBusinessValue(card.target_value, card.unit)}
                  </p>
                </div>
                <div className={`${PANEL_SUB} px-4 py-3 text-sm leading-6 text-slate-300`}>
                  <span className="text-slate-500">动作：</span>
                  {card.next_step}
                </div>
                <div className="rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-3 text-sm leading-6 text-cyan-50">
                  <span className="text-cyan-200/80">预期改善：</span>
                  {card.expected_uplift}
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </section>
  );
}

function WeeklyFocusPanel({
  overview,
  selectedRole,
}: {
  overview: OverviewResponse | null;
  selectedRole: PerspectiveRole;
}) {
  const focusList: WeeklyFocusItem[] = overview?.weekly_focus ?? [];
  const visibleItems =
    selectedRole === "SM"
      ? focusList.filter((item) => item.owner_role === "SM").slice(0, 3)
      : focusList.slice(0, 3);

  return (
    <section className={`mt-4 ${PANEL_SHELL} p-4`}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className={EYEBROW}>
            本周经营关注清单
          </p>
          <h2 className={SECTION_TITLE}>
            这一周先推进什么
          </h2>
        </div>
      </div>

      <div className="mt-3 grid gap-3">
        {visibleItems.length === 0 ? (
          <div className="rounded-2xl border border-white/10 bg-black/15 px-4 py-10 text-center text-sm text-slate-400">
            暂无本周关注清单
          </div>
        ) : (
          visibleItems.map((item, index) => (
            <div
              key={`${item.title}-${index}`}
              className={`${PANEL_SUB_DARK} p-4`}
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                    No.{index + 1} · {item.owner_label}
                  </p>
                  <h3 className="mt-1 text-base font-semibold text-white">
                    {item.title}
                  </h3>
                </div>
                <div className="rounded-full border border-white/8 px-3 py-1 text-xs text-slate-300">
                  {item.due_window}
                </div>
              </div>

              <div className="mt-3 grid gap-3 md:grid-cols-[1fr_1fr]">
                <div className="text-sm leading-6 text-slate-300">
                  <span className="text-slate-500">为什么抓：</span>
                  {item.reason}
                </div>
                <div className="text-sm leading-6 text-slate-300">
                  <span className="text-slate-500">要做什么：</span>
                  {item.action}
                </div>
              </div>
              <div className="mt-3 rounded-2xl border border-cyan-200/10 bg-cyan-200/5 px-4 py-3 text-sm leading-6 text-cyan-50">
                <span className="text-cyan-200/80">预期结果：</span>
                {item.expected_result}
              </div>
            </div>
          ))
        )}
      </div>
    </section>
  );
}

export function Dashboard() {
  const uploadInputRef = useRef<HTMLInputElement | null>(null);
  const mainScrollRef = useRef<HTMLElement | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [uploadReport, setUploadReport] = useState<UploadReport | null>(null);
  const [showUploadReadiness, setShowUploadReadiness] = useState(false);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(false);
  const [filters, setFilters] = useState<Filters>(initialFilters);
  const [selectedRole, setSelectedRole] = useState<PerspectiveRole>("GM");
  const [activeStep, setActiveStep] = useState("step-entry");
  const [question, setQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState<ChatHistoryItem[]>([]);
  const [llmStatus, setLlmStatus] = useState<LlmStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [chatting, setChatting] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const options = useMemo(() => {
    if (!overview) {
      return { region: [], channel: [], owner_role: [], store: [] };
    }
    return {
      region: overview.breakdowns.region.map((item) => item.dimension),
      channel: overview.breakdowns.channel.map((item) => item.dimension),
      owner_role: overview.breakdowns.role.map((item) => item.dimension),
      store: overview.breakdowns.store.map((item) => item.dimension),
    };
  }, [overview]);

  const metrics = overview?.metrics;
  const currentRoleView = overview?.role_views?.roles?.[selectedRole] ?? null;
  const roleTabs: PerspectiveRole[] = ["GM", "SM", "CA"];
  const activeRoleExperience = roleExperience[selectedRole];
  const filterExperience: Record<
    PerspectiveRole,
    {
      eyebrow: string;
      title: string;
      helper: string;
      primary: Array<keyof Filters>;
      advanced: Array<keyof Filters>;
      impact: string[];
    }
  > = {
    GM: {
      eyebrow: "分析范围",
      title: "先限定经营口径",
      helper:
        "这里的选择会影响整页经营结论和 AI 回答。总经理通常先看区域、渠道，再按需要展开到门店。",
      primary: ["region", "channel"],
      advanced: ["store", "owner_role"],
      impact: ["老板一句话", "经营信号", "机会池", "漏斗", "AI 回答"],
    },
    SM: {
      eyebrow: "查看范围",
      title: "先限定门店与渠道",
      helper:
        "这里不是只影响右侧表格，而是会重算整页分析。销售经理建议优先按门店、渠道定位执行问题。",
      primary: ["region", "channel", "store"],
      advanced: ["owner_role"],
      impact: ["管理简报", "漏斗卡点", "动作建议", "门店拆解", "AI 回答"],
    },
    CA: {
      eyebrow: "客户范围",
      title: "先限定自己要看的客户池",
      helper:
        "当前选择会同步影响机会排序、备注信号和对话建议。销售顾问一般先按门店、渠道缩小范围。",
      primary: ["store", "channel"],
      advanced: ["region", "owner_role"],
      impact: ["优先客户", "跟进动作", "备注信号", "对话建议"],
    },
  };
  const filterLabels: Record<keyof Filters, string> = {
    region: "区域",
    channel: "渠道",
    owner_role: "岗位",
    store: "门店",
  };
  const activeFilterExperience = filterExperience[selectedRole];
  const visibleAdvancedFilters =
    selectedRole !== "GM" || showAdvancedFilters
      ? activeFilterExperience.advanced
      : [];
  const hasDashboardData = safeNumber(overview?.record_count) > 0;
  const uploadMissingCount =
    safeNumber(uploadReport?.missing_required_fields.length) +
    safeNumber(uploadReport?.missing_optional_fields.length);
  const uploadStatusLabel = uploading
    ? "导入中"
    : uploadReport
      ? uploadReport.can_import
        ? "可分析"
        : "待补字段"
      : "待上传";
  const uploadStatusTone = uploading
    ? "border-cyan-300/20 bg-cyan-300/10 text-cyan-100"
    : uploadReport
      ? uploadReport.can_import
        ? "border-emerald-300/20 bg-emerald-300/10 text-emerald-100"
        : "border-amber-300/20 bg-amber-300/10 text-amber-100"
      : "border-white/10 bg-white/[0.04] text-slate-300";
  const uploadStatusDetail = uploadReport
    ? uploadReport.can_import
      ? "字段满足当前分析要求"
      : `待补 ${uploadMissingCount} 个字段后可获得更完整分析`
    : "上传后查看字段识别和补数建议";
  const visibleNavSteps = useMemo(() => {
    const stepKeys: NavStepKey[] = hasDashboardData
      ? ["entry", ...roleSectionOrder[selectedRole]]
      : ["entry"];

    return stepKeys.map((key, index) => ({
      key,
      id: navStepRegistry[key].id,
      label: `${index + 1}`.padStart(2, "0"),
      title: navStepRegistry[key].title[selectedRole],
      helper: navStepRegistry[key].helper[selectedRole],
    }));
  }, [hasDashboardData, selectedRole]);

  async function loadOverview(
    nextFilters: Filters,
    options?: { skipLoadingState?: boolean },
  ) {
    if (!options?.skipLoadingState) {
      setLoading(true);
    }
    setError("");
    try {
      const data = await fetchOverview(nextFilters);
      setOverview(data);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    async function initializeDashboard() {
      await loadOverview(initialFilters, { skipLoadingState: true });
      try {
        const status = await fetchLlmStatus();
        setLlmStatus(status);
      } catch {
        return;
      }
    }

    void initializeDashboard();
  }, []);

  useEffect(() => {
    function updateActiveStep() {
      let currentStep = visibleNavSteps[0]?.id ?? "step-entry";
      for (const step of visibleNavSteps) {
        const element = document.getElementById(step.id);
        if (!element) continue;
        const top = element.getBoundingClientRect().top;
        if (top <= 180) {
          currentStep = step.id;
        }
      }
      setActiveStep(currentStep);
    }

    updateActiveStep();
    const scrollContainer = mainScrollRef.current;
    window.addEventListener("scroll", updateActiveStep, { passive: true });
    scrollContainer?.addEventListener("scroll", updateActiveStep, { passive: true });
    return () => {
      window.removeEventListener("scroll", updateActiveStep);
      scrollContainer?.removeEventListener("scroll", updateActiveStep);
    };
  }, [visibleNavSteps, selectedRole, overview]);

  useEffect(() => {
    if (selectedRole !== "GM") {
      setShowAdvancedFilters(true);
      return;
    }
    setShowAdvancedFilters(false);
  }, [selectedRole]);

  async function handleFilterChange(name: keyof Filters, value: string) {
    const nextFilters = { ...filters, [name]: value };
    setFilters(nextFilters);
    await loadOverview(nextFilters);
  }

  async function handleUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const payload = await uploadDataset(file);
      setUploadReport(payload.report);
      if (payload.analysis) {
        setFilters(initialFilters);
        setOverview(payload.analysis);
        await loadOverview(initialFilters, { skipLoadingState: true });
        setChatHistory((previous) => [
          ...previous,
          {
            role: "assistant",
            content: "新数据已导入，并已通过字段校验，概览已更新。",
            intent: "upload",
            mode: "rule",
          },
        ]);
      } else {
        setChatHistory((previous) => [
          ...previous,
          {
            role: "assistant",
            content:
              "表格已解析，但还缺少关键字段；请先根据适配报告补齐后再做正式分析。",
            intent: "upload",
            mode: "rule",
          },
        ]);
      }
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "上传失败");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function handleAsk(nextQuestion?: string) {
    const prompt = (nextQuestion ?? question).trim();
    if (!prompt) return;
    setChatting(true);
    setError("");
    const scopedPrompt = `${selectedRole}视角：${prompt}`;
    const nextHistory = [
      ...chatHistory,
      { role: "user" as const, content: prompt },
    ];
    setChatHistory(nextHistory);
    try {
      const data = await sendQuestion(scopedPrompt, filters, nextHistory);
      setOverview(data.overview);
      setChatHistory([
        ...nextHistory,
        {
          role: "assistant",
          content: data.answer,
          intent: data.intent,
          mode: data.mode,
        },
      ]);
      setQuestion("");
      setLlmStatus((previous) =>
        previous
          ? {
              ...previous,
              enabled: data.llm_enabled,
              provider: data.llm_provider,
              model: data.llm_model,
              mode_label: data.mode === "llm" ? "真实大模型" : previous.mode_label,
            }
          : previous,
      );
    } catch (chatError) {
      setChatHistory(chatHistory);
      setError(chatError instanceof Error ? chatError.message : "提问失败");
    } finally {
      setChatting(false);
    }
  }

  const roleMetricCards = useMemo(() => {
    if (!metrics) return [];

    if (selectedRole === "GM") {
      return [
        {
          label: "净有效线索",
          value: `${Math.round(safeNumber(metrics.net_valid_leads))}`,
          accent: "linear-gradient(90deg,#60a5fa,#22d3ee)",
          helper: "可经营线索池",
        },
        {
          label: "成交率",
          value: formatPct(metrics.deal_rate),
          accent: "linear-gradient(90deg,#c084fc,#8b5cf6)",
          helper: `成交 ${Math.round(safeNumber(metrics.deal_count))} 条`,
        },
        {
          label: "战败率",
          value: formatPct(metrics.loss_rate),
          accent: "linear-gradient(90deg,#f87171,#fb7185)",
          helper: "结果层风险",
        },
        {
          label: "其他收入",
          value: formatBusinessValue(metrics.supplemental_revenue_total, "currency"),
          accent: "linear-gradient(90deg,#2dd4bf,#14b8a6)",
          helper: "补充经营价值",
        },
      ];
    }

    if (selectedRole === "SM") {
      return [
        {
          label: "成交率",
          value: formatPct(metrics.deal_rate),
          accent: "linear-gradient(90deg,#c084fc,#8b5cf6)",
          helper: "结果指标",
        },
        {
          label: "24H 接通率",
          value: formatPct(metrics.connect_24h_rate),
          accent: "linear-gradient(90deg,#34d399,#22c55e)",
          helper: "时效执行",
        },
        {
          label: "到店率",
          value: formatPct(metrics.visit_rate),
          accent: "linear-gradient(90deg,#f59e0b,#f97316)",
          helper: "邀约承接",
        },
        {
          label: "超48H未跟进",
          value: formatPct(metrics.overdue_48h_ratio),
          accent: "linear-gradient(90deg,#fb7185,#ef4444)",
          helper: "执行掉线",
        },
      ];
    }

    return [
      {
        label: "高意向待推进",
        value: `${Math.round(safeNumber(currentRoleView?.focus_metrics?.[0]?.value))}`,
        accent: "linear-gradient(90deg,#60a5fa,#22d3ee)",
        helper: "优先机会池",
      },
      {
        label: "72H 加微率",
        value: formatPct(metrics.wechat_conversion_72h),
        accent: "linear-gradient(90deg,#34d399,#22c55e)",
        helper: "首通承接",
      },
      {
        label: "已到店待转化",
        value: `${Math.max(
          safeNumber(metrics.visit_count) - safeNumber(metrics.deal_count),
          0,
        )}`,
        accent: "linear-gradient(90deg,#f59e0b,#f97316)",
        helper: "临门一脚",
      },
      {
        label: "未成交但有价值",
        value: `${overview?.qualitative?.non_deal_revenue_lead_count ?? 0}`,
        accent: "linear-gradient(90deg,#2dd4bf,#14b8a6)",
        helper: "可继续经营",
      },
    ];
  }, [metrics, selectedRole, currentRoleView, overview?.qualitative?.non_deal_revenue_lead_count]);

  const quickQuestions = useMemo(() => {
    const roleSpecific = currentRoleView?.recommended_questions ?? [];
    const common =
      selectedRole === "GM"
        ? ["老板下一步最该做什么？", "当前哪些指标没达标？", "谁在拖后腿？"]
        : selectedRole === "SM"
          ? ["当前漏斗卡在哪一段？", "哪个门店最需要复盘？", "本周先抓什么？"]
          : ["最值得优先跟进的机会有哪些？", "备注里看出了什么？", "下一步怎么推进？"];

    return Array.from(new Set([...roleSpecific, ...common])).slice(0, 4);
  }, [currentRoleView, selectedRole]);

  const latestAssistantReply = useMemo(() => {
    for (let index = chatHistory.length - 1; index >= 0; index -= 1) {
      if (chatHistory[index]?.role === "assistant") {
        return chatHistory[index];
      }
    }
    return null;
  }, [chatHistory]);

  function renderSectionGroup(section: SectionGroupKey) {
    switch (section) {
      case "brief":
        return (
          <div key={section} id="step-brief" className="scroll-mt-6">
            <ExecutiveBriefPanel overview={overview} />
          </div>
        );
      case "signals":
        return (
          <div key={section} id="step-signals" className="scroll-mt-6">
            <SignalPanel overview={overview} />
          </div>
        );
      case "opportunities":
        return (
          <div key={section} id="step-opportunities" className="scroll-mt-6">
            <OpportunityPoolPanel overview={overview} />
          </div>
        );
      case "roles":
        return (
          <div key={section} id="step-roles" className="scroll-mt-6">
            <RolePerspectivePanel overview={overview} selectedRole={selectedRole} />
          </div>
        );
      case "performance":
        if (selectedRole === "GM") {
          return (
            <div key={section} id="step-funnel" className="scroll-mt-6 space-y-4">
              <FunnelPanel overview={overview} />
            </div>
          );
        }
        if (selectedRole === "SM") {
          return (
            <div key={section} id="step-funnel" className="scroll-mt-6 space-y-4">
              <TrendTimeline overview={overview} />
              <FunnelPanel overview={overview} />
              <AttributionPanel overview={overview} />
            </div>
          );
        }
        return (
          <div key={section} id="step-funnel" className="scroll-mt-6 space-y-4">
            <QualitativePanel overview={overview} />
          </div>
        );
      case "actions":
        return (
          <div key={section} id="step-actions" className="scroll-mt-6 space-y-4">
            <ActionCardsPanel overview={overview} selectedRole={selectedRole} />
            {selectedRole === "SM" ? (
              <WeeklyFocusPanel overview={overview} selectedRole={selectedRole} />
            ) : null}
          </div>
        );
      case "details":
        return (
          <section
            key={section}
            id="step-details"
            className="scroll-mt-6 grid gap-4 xl:grid-cols-[0.88fr_1.12fr]"
          >
            <div className={`${PANEL_SHELL} p-4`}>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className={EYEBROW}>{activeFilterExperience.eyebrow}</p>
                  <h2 className={SECTION_TITLE}>{activeFilterExperience.title}</h2>
                </div>
                <button
                  type="button"
                  className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-300 hover:bg-white/6"
                  onClick={() => {
                    setFilters(initialFilters);
                    loadOverview(initialFilters);
                  }}
                >
                  重置
                </button>
              </div>
              <p className="mt-3 text-sm leading-6 text-slate-400">
                {activeFilterExperience.helper}
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {activeFilterExperience.impact.map((item) => (
                  <span
                    key={`${selectedRole}-${item}`}
                    className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-slate-300"
                  >
                    影响 {item}
                  </span>
                ))}
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {activeFilterExperience.primary.map((key) => (
                  <label key={key} className="text-sm text-slate-300">
                    <span className="mb-2 block text-xs uppercase tracking-[0.2em] text-slate-500">
                      {filterLabels[key]}
                    </span>
                    <select
                      className="w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-white outline-none"
                      value={filters[key]}
                      onChange={(event) =>
                        handleFilterChange(key, event.target.value)
                      }
                    >
                      <option value="">全部{filterLabels[key]}</option>
                      {options[key].map((option) => (
                        <option key={`${key}-${option}`} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              {activeFilterExperience.advanced.length > 0 ? (
                <div className="mt-4">
                  {selectedRole === "GM" ? (
                    <button
                      type="button"
                      className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-2 text-xs text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
                      onClick={() => setShowAdvancedFilters((current) => !current)}
                    >
                      {showAdvancedFilters ? "收起高级筛选" : "展开高级筛选"}
                    </button>
                  ) : null}
                  {visibleAdvancedFilters.length > 0 ? (
                    <div className="mt-3 grid gap-3 md:grid-cols-2">
                      {visibleAdvancedFilters.map((key) => (
                        <label key={key} className="text-sm text-slate-300">
                          <span className="mb-2 block text-xs uppercase tracking-[0.2em] text-slate-500">
                            {filterLabels[key]}
                          </span>
                          <select
                            className="w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-white outline-none"
                            value={filters[key]}
                            onChange={(event) =>
                              handleFilterChange(key, event.target.value)
                            }
                          >
                            <option value="">全部{filterLabels[key]}</option>
                            {options[key].map((option) => (
                              <option key={`${key}-${option}`} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        </label>
                      ))}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              {selectedRole === "GM" ? (
                <>
                  <BreakdownTable
                    title="区域表现"
                    rows={overview?.breakdowns.region ?? []}
                  />
                  <BreakdownTable
                    title="渠道表现"
                    rows={overview?.breakdowns.channel ?? []}
                  />
                </>
              ) : (
                <>
                  <BreakdownTable
                    title="门店表现"
                    rows={overview?.breakdowns.store ?? []}
                  />
                  <BreakdownTable
                    title="渠道表现"
                    rows={overview?.breakdowns.channel ?? []}
                  />
                </>
              )}
            </div>
          </section>
        );
      default:
        return null;
    }
  }

  function scrollToStep(stepId: string) {
    const element = document.getElementById(stepId);
    if (!element) return;
    element.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <div className="min-h-screen bg-[radial-gradient(circle_at_top,_rgba(9,180,219,0.12),_transparent_28%),linear-gradient(180deg,_#050811_0%,_#09101b_50%,_#04070d_100%)] text-slate-100 xl:h-screen xl:overflow-hidden">
      <div className="mx-auto max-w-[1780px] px-4 py-5 lg:px-5 xl:flex xl:h-full xl:flex-col">
        <section className={`mb-4 ${PANEL_SHELL} px-4 py-3 xl:flex-none`}>
          <div className="flex flex-wrap items-center gap-3 xl:flex-nowrap">
            <div className="min-w-0 xl:w-[260px]">
              <p className="text-[11px] uppercase tracking-[0.36em] text-cyan-300/75">
                Auto Sales Agent
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <h1 className="text-lg font-semibold text-white">
                  汽车销售经营驾驶舱
                </h1>
                <span className="rounded-full border border-white/8 bg-white/5 px-3 py-1 text-[11px] uppercase tracking-[0.2em] text-slate-300">
                  {getRoleDisplay(selectedRole)}
                </span>
              </div>
            </div>

            <div className="grid flex-1 gap-2 md:grid-cols-3">
              {roleTabs.map((role) => {
                const active = selectedRole === role;
                const meta = roleExperience[role];

                return (
                  <button
                    key={role}
                    type="button"
                    onClick={() => setSelectedRole(role)}
                    className={`rounded-[16px] border px-3 py-2.5 text-left transition ${
                      active
                        ? "border-cyan-300/28 bg-cyan-300/14 shadow-[0_0_0_1px_rgba(103,232,249,0.12)]"
                        : "border-white/8 bg-white/4 hover:border-cyan-300/18 hover:bg-white/7"
                    }`}
                  >
                    <p className={`text-sm font-semibold ${active ? "text-white" : "text-slate-200"}`}>
                      {getRoleDisplay(role)}
                    </p>
                    <p className="mt-1 text-xs leading-5 text-slate-400">
                      {meta.tabHint}
                    </p>
                  </button>
                );
              })}
            </div>

            <div className={`${PANEL_SUB_DARK} flex min-w-[320px] items-center justify-between gap-4 px-4 py-3`}>
              <div className="min-w-0 flex-1">
                <p className="text-[11px] uppercase tracking-[0.28em] text-amber-300/75">
                  Excel Upload
                </p>
                <h3 className="mt-1 text-sm font-semibold text-white">
                  上传经营数据
                </h3>
                <p className="mt-1 text-xs leading-5 text-slate-400">{uploadStatusDetail}</p>
              </div>
              <div className="flex items-center gap-2 self-start">
                <div className={`rounded-full border px-3 py-1 text-[11px] uppercase tracking-[0.22em] ${uploadStatusTone}`}>
                  {uploadStatusLabel}
                </div>
                <button
                  type="button"
                  className="rounded-full border border-white/10 bg-white/6 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/10"
                  onClick={() => setShowUploadReadiness(true)}
                >
                  数据可用性
                </button>
                {hasDashboardData ? (
                  <>
                    <button
                      type="button"
                      className="rounded-full border border-white/10 bg-white/6 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/10"
                      onClick={() => uploadInputRef.current?.click()}
                    >
                      重新上传
                    </button>
                    <button
                      type="button"
                      className="rounded-full border border-cyan-300/16 bg-cyan-300/10 px-3 py-2 text-xs text-cyan-100 transition hover:bg-cyan-300/16"
                      onClick={() => {
                        setActiveStep("step-entry");
                        scrollToStep("step-entry");
                      }}
                    >
                      预览
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="rounded-full border border-white/10 bg-white/6 px-3 py-2 text-xs text-slate-200 transition hover:bg-white/10"
                    onClick={() => uploadInputRef.current?.click()}
                  >
                    上传
                  </button>
                )}
              </div>
              <input
                ref={uploadInputRef}
                className="hidden"
                type="file"
                accept=".xlsx,.xls"
                onChange={handleUpload}
              />
            </div>
          </div>
        </section>

        <div className="xl:hidden xl:flex-none">
          <div className="mb-4 flex gap-2 overflow-x-auto pb-1">
            {visibleNavSteps.map((step) => (
              <button
                key={step.id}
                type="button"
                onClick={() => {
                  setActiveStep(step.id);
                  scrollToStep(step.id);
                }}
                className={`whitespace-nowrap rounded-full border px-3 py-2 text-xs uppercase tracking-[0.22em] transition ${
                  activeStep === step.id
                    ? "border-cyan-300/30 bg-cyan-300/15 text-cyan-50"
                    : "border-white/10 bg-white/5 text-slate-300"
                }`}
              >
                {step.label} {step.title}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-4 xl:min-h-0 xl:flex-1 xl:grid-cols-[148px_minmax(0,1fr)_360px] 2xl:grid-cols-[156px_minmax(0,1fr)_380px]">
          <aside className="hidden xl:block xl:min-h-0">
            <div className={`space-y-4 ${PANEL_SHELL} px-3 py-4 xl:flex xl:h-full xl:flex-col`}>
              <div className="border-b border-white/8 pb-4">
                <p className="text-[10px] uppercase tracking-[0.34em] text-cyan-300/75">
                  Navigator
                </p>
                <h2 className="mt-3 text-sm font-semibold text-white">
                  {getRoleDisplay(selectedRole, "full")}
                </h2>
                <p className="mt-2 text-[11px] leading-5 text-slate-500">
                  {activeRoleExperience.topline}
                </p>
              </div>

              <nav className="xl:flex-1 xl:overflow-y-auto">
                {visibleNavSteps.map((step, index) => (
                  <button
                    key={step.id}
                    type="button"
                    onClick={() => {
                      setActiveStep(step.id);
                      scrollToStep(step.id);
                    }}
                    className="group flex w-full gap-3 pb-4 text-left last:pb-0"
                  >
                    <span className="relative flex w-3 shrink-0 justify-center">
                      <span
                        className={`mt-1 h-2.5 w-2.5 rounded-full border transition ${
                          activeStep === step.id
                            ? "border-cyan-200 bg-cyan-300 shadow-[0_0_0_4px_rgba(34,211,238,0.12)]"
                            : "border-white/18 bg-white/8 group-hover:border-cyan-300/30"
                        }`}
                      />
                      {index < visibleNavSteps.length - 1 ? (
                        <span
                          className={`absolute top-5 h-[calc(100%+4px)] w-px ${
                            activeStep === step.id ? "bg-cyan-300/28" : "bg-white/10"
                          }`}
                        />
                      ) : null}
                    </span>
                    <span className="min-w-0">
                      <span
                        className={`block text-[12px] font-medium leading-5 transition ${
                          activeStep === step.id ? "text-white" : "text-slate-300"
                        }`}
                      >
                        {step.title}
                      </span>
                      <span className="mt-0.5 block text-[10px] leading-4 text-slate-500">
                        {step.helper}
                      </span>
                    </span>
                  </button>
                ))}
              </nav>
            </div>
          </aside>

          <main
            ref={mainScrollRef}
            className="min-w-0 space-y-4 xl:min-h-0 xl:overflow-y-auto xl:pr-2"
          >
            {error ? (
              <div className="rounded-2xl border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
                {error}
              </div>
            ) : null}

            {!hasDashboardData ? (
              <section id="step-entry" className="scroll-mt-6 space-y-4">
                <label
                  className={`${PANEL_SHELL} flex min-h-[520px] cursor-pointer flex-col items-center justify-center p-8 text-center transition hover:border-cyan-200/35 hover:bg-white/7`}
                >
                  <div className="mx-auto max-w-2xl">
                    <p className="text-[11px] uppercase tracking-[0.32em] text-cyan-300/75">
                      Upload First
                    </p>
                    <h2 className="mt-4 text-4xl font-semibold text-white">
                      先上传经营数据，再生成角色化分析
                    </h2>
                    <p className="mt-4 text-base leading-8 text-slate-300">
                      当前页面会根据 {getRoleDisplay(selectedRole)}
                      视角自动切换指标、模块顺序和 AI 对话提示。请先导入 Excel，
                      再进入完整经营驾驶舱。
                    </p>
                    <div className="mt-8 inline-flex items-center gap-3 rounded-full border border-cyan-300/20 bg-cyan-300/10 px-5 py-3 text-sm text-cyan-50">
                      <span>选择 Excel 文件</span>
                      <span className="rounded-full border border-white/10 bg-white/8 px-3 py-1 text-xs text-slate-200">
                        .xlsx / .xls
                      </span>
                    </div>
                  </div>
                  <input
                    className="hidden"
                    type="file"
                    accept=".xlsx,.xls"
                    onChange={handleUpload}
                  />
                </label>

                <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_260px]">
                  <div className={`${PANEL_SHELL} p-4`}>
                    <p className={EYEBROW}>上传后会自动完成</p>
                    <h3 className="mt-2 text-lg font-semibold text-white">字段识别与可用性检查</h3>
                    <p className="mt-2 text-sm leading-6 text-slate-300">
                      数据质量报告已收进顶部的
                      <span className="mx-1 rounded-full border border-white/10 bg-white/[0.05] px-2 py-0.5 text-[11px] text-slate-200">
                        数据可用性
                      </span>
                      按钮里。主界面只保留经营内容，需要时再查看字段缺失和补数建议。
                    </p>
                  </div>
                  <div className={`${PANEL_SHELL} p-4`}>
                    <p className={EYEBROW}>当前角色提示</p>
                    <h3 className="mt-2 text-lg font-semibold text-white">
                      {getRoleDisplay(selectedRole)}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-slate-300">
                      {activeRoleExperience.helper}
                    </p>
                  </div>
                </div>
              </section>
            ) : (
              <>
                <section id="step-entry" className="scroll-mt-6 space-y-4">
                  <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-4">
                    {roleMetricCards.map((item) => (
                      <MetricCard
                        key={`${selectedRole}-${item.label}`}
                        label={item.label}
                        value={loading ? "--" : item.value}
                        accent={item.accent}
                        helper={item.helper}
                      />
                    ))}
                  </div>
                </section>

                {roleSectionOrder[selectedRole].map((section) => renderSectionGroup(section))}
              </>
            )}
          </main>

          <aside className="min-w-0 xl:min-h-0">
            <div className={`${PANEL_SHELL} bg-[#0a111d]/94 p-5 xl:flex xl:h-full xl:flex-col`}>
              <div className="max-w-[14rem]">
                <h2 className="text-[22px] font-semibold leading-[1.22] text-white">
                  {activeRoleExperience.greeting}
                </h2>
              </div>

              <div className="mt-8 flex min-h-0 flex-1 flex-col">
                <div className="flex-1" />
                {latestAssistantReply ? (
                  <div className="max-h-[168px] overflow-y-auto rounded-[18px] border border-white/8 bg-white/[0.03] px-4 py-3 text-[13px] leading-6 text-slate-200">
                    <pre className="whitespace-pre-wrap font-sans">
                      {latestAssistantReply.content}
                    </pre>
                  </div>
                ) : null}
              </div>

              <div className="mt-4">
                {hasDashboardData ? (
                  <div className="flex flex-wrap gap-2">
                    {quickQuestions.map((item) => (
                      <button
                        key={item}
                        className="rounded-full border border-white/8 bg-white/[0.03] px-3 py-1.5 text-[12px] text-slate-300 transition hover:border-cyan-300/18 hover:text-cyan-100"
                        onClick={() => handleAsk(item)}
                        type="button"
                      >
                        {item}
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className={`${PANEL_SUB} px-4 py-4 text-sm leading-6 text-slate-400`}>
                    请先上传经营数据，再开始角色化分析对话。
                  </div>
                )}
              </div>

              <div className="mt-3 rounded-[26px] border border-white/8 bg-[linear-gradient(180deg,rgba(17,24,39,0.95),rgba(12,19,31,0.98))] px-2.5 py-2.5 shadow-[0_10px_24px_rgba(0,0,0,0.18)]">
                <textarea
                  className="min-h-[72px] w-full resize-none bg-transparent px-2 py-1 text-sm leading-7 text-slate-100 outline-none placeholder:text-slate-500"
                  placeholder={
                    hasDashboardData
                      ? activeRoleExperience.placeholder
                      : "请先上传 Excel 经营数据，再开始角色化分析对话。"
                  }
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  disabled={!hasDashboardData}
                />
                <div className="mt-2 flex items-center justify-between gap-3 px-2 pt-1">
                  <div className="flex items-center gap-2">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-xl leading-none text-slate-300">
                      +
                    </span>
                    <span className="rounded-full border border-white/8 bg-white/[0.03] px-3 py-1 text-[12px] text-slate-300">
                      {getRoleDisplay(selectedRole)}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="rounded-full bg-cyan-300 px-4 py-1.5 text-sm font-medium text-slate-950 transition hover:bg-cyan-200 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
                    onClick={() => handleAsk()}
                    disabled={chatting || !hasDashboardData}
                  >
                    {chatting ? "分析中" : "发送"}
                  </button>
                </div>
              </div>
            </div>
          </aside>
        </div>
      </div>
      <UploadReadinessDialog
        open={showUploadReadiness}
        report={uploadReport}
        onClose={() => setShowUploadReadiness(false)}
      />
    </div>
  );
}
