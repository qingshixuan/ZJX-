export type MetricBag = {
  total_leads: number;
  net_valid_leads: number;
  high_value_lead_ratio: number;
  connect_24h_rate: number;
  connect_2d_rate: number;
  wechat_conversion_72h: number;
  sla_timely_rate: number;
  visit_count: number;
  visit_rate: number;
  test_drive_rate: number;
  deal_count: number;
  deal_rate: number;
  loss_count: number;
  loss_rate: number;
  overdue_48h_ratio: number;
  supplemental_revenue_total: number;
  supplemental_revenue_lead_count: number;
  top_loss_reasons: { reason: string; count: number }[];
};

export type BreakdownRow = {
  dimension: string;
  net_valid_leads: number;
  visit_rate: number;
  deal_rate: number;
  connect_24h_rate: number;
};

export type TrendPoint = {
  label: string;
  date: string;
  net_valid_leads: number;
  deal_count: number;
  visit_count: number;
  deal_rate: number;
  visit_rate: number;
  connect_24h_rate: number;
};

export type PeriodComparison = {
  window_days: number;
  current_label: string;
  previous_label: string;
  current_metrics: MetricBag;
  previous_metrics: MetricBag;
  deltas: Record<string, number>;
};

export type FunnelStage = {
  key: string;
  label: string;
  count: number;
  rate_to_base: number;
  rate_to_previous: number;
  drop_count: number;
};

export type FunnelPayload = {
  stages: FunnelStage[];
  bottleneck: {
    from_stage: string;
    to_stage: string;
    lost_count: number;
    drop_rate: number;
    message: string;
  };
  outcomes: {
    deal_count: number;
    loss_count: number;
    deal_rate: number;
    loss_rate: number;
  };
};

export type UploadMappedField = {
  standard_field: string;
  standard_label: string;
  source_column: string;
  confidence: string;
  required: boolean;
};

export type UploadMetricAvailability = {
  metric: string;
  label: string;
  ready: boolean;
  missing_fields: string[];
};

export type UploadReport = {
  can_import: boolean;
  raw_columns: string[];
  mapped_fields: UploadMappedField[];
  missing_required_fields: { field: string; label: string }[];
  missing_optional_fields: { field: string; label: string }[];
  unmapped_columns: string[];
  warnings: string[];
  metric_availability: UploadMetricAvailability[];
  recommended_actions: string[];
};

export type AttributionRow = {
  segment: string;
  net_valid_leads: number;
  deal_rate: number;
  visit_rate: number;
  connect_24h_rate: number;
  wechat_conversion_72h: number;
  deal_rate_gap: number;
  visit_rate_gap: number;
  connect_24h_rate_gap: number;
  wechat_conversion_72h_gap: number;
  contribution_score: number;
  primary_issue: string;
  summary: string;
};

export type AttributionIssue = {
  dimension: string;
  dimension_label: string;
  segment: string;
  contribution_score: number;
  primary_issue: string;
  summary: string;
};

export type AttributionPayload = {
  summary: string;
  baseline: {
    deal_rate: number;
    visit_rate: number;
    connect_24h_rate: number;
    wechat_conversion_72h: number;
  };
  top_issues: AttributionIssue[];
  dimensions: {
    region: {
      label: string;
      rows: AttributionRow[];
      weakest_segment: AttributionRow | null;
    };
    channel: {
      label: string;
      rows: AttributionRow[];
      weakest_segment: AttributionRow | null;
    };
    store: {
      label: string;
      rows: AttributionRow[];
      weakest_segment: AttributionRow | null;
    };
    owner_role: {
      label: string;
      rows: AttributionRow[];
      weakest_segment: AttributionRow | null;
    };
  };
};

export type QualitativeRevenueType = {
  supplemental_revenue_type: string;
  amount: number;
  lead_count: number;
};

export type QualitativeSignal = {
  label: string;
  count: number;
};

export type QualitativePayload = {
  has_note_data: boolean;
  supplemental_revenue_total: number;
  supplemental_revenue_lead_count: number;
  non_deal_revenue_lead_count: number;
  top_revenue_types: QualitativeRevenueType[];
  note_signals: QualitativeSignal[];
  summary: string;
};

export type BusinessMetricUnit = "rate" | "count" | "currency";

export type RoleViewMetric = {
  label: string;
  value: number;
  unit: BusinessMetricUnit;
  helper: string;
};

export type RoleView = {
  role: "GM" | "SM" | "CA";
  role_label: string;
  audience_label: string;
  summary: string;
  key_message: string;
  focus_metrics: RoleViewMetric[];
  watch_items: string[];
  recommended_questions: string[];
};

export type RoleViewsPayload = {
  default_role: "GM" | "SM" | "CA";
  roles: {
    GM: RoleView;
    SM: RoleView;
    CA: RoleView;
  };
};

export type ActionCard = {
  id: string;
  priority: "P1" | "P2" | "P3";
  title: string;
  owner_role: "GM" | "SM" | "CA";
  owner_label: string;
  target_metric: string;
  current_value: number;
  target_value: number;
  unit: BusinessMetricUnit;
  expected_uplift: string;
  reason: string;
  next_step: string;
};

export type WeeklyFocusItem = {
  title: string;
  owner_role: "GM" | "SM" | "CA";
  owner_label: string;
  reason: string;
  action: string;
  due_window: string;
  expected_result: string;
};

export type BusinessHealthStatus = "good" | "watch" | "risk";

export type SignalMetric = {
  key: string;
  label: string;
  current_value: number;
  target_value: number;
  unit: BusinessMetricUnit;
  status: BusinessHealthStatus;
  gap_text: string;
  summary: string;
};

export type OpportunityItem = {
  key: string;
  label: string;
  count: number;
  priority: "P1" | "P2" | "P3";
  summary: string;
  next_step: string;
};

export type ExecutiveBrief = {
  headline: string;
  summary: string;
  top_risk: string;
  top_opportunity: string;
  next_step: string;
};

export type OverviewResponse = {
  filters: Record<string, string>;
  record_count: number;
  metrics: MetricBag;
  comparison: Record<string, number>;
  trend: TrendPoint[];
  period_comparison: PeriodComparison;
  funnel: FunnelPayload;
  attribution: AttributionPayload;
  qualitative: QualitativePayload;
  role_views: RoleViewsPayload;
  action_cards: ActionCard[];
  weekly_focus: WeeklyFocusItem[];
  signals: SignalMetric[];
  opportunities: OpportunityItem[];
  executive_brief: ExecutiveBrief;
  breakdowns: {
    region: BreakdownRow[];
    channel: BreakdownRow[];
    role: BreakdownRow[];
    store: BreakdownRow[];
  };
  diagnosis: {
    findings: string[];
    actions: string[];
  };
};

export type ChatResponse = {
  filters: Record<string, string>;
  intent: string;
  answer: string;
  overview: OverviewResponse;
  mode: "rule" | "llm";
  llm_enabled: boolean;
  llm_provider: string;
  llm_model: string;
  llm_error: string | null;
};

export type UploadResponse = {
  message: string;
  report: UploadReport;
  analysis: OverviewResponse | null;
};

export type ChatHistoryItem = {
  role: "user" | "assistant";
  content: string;
  intent?: string;
  mode?: "rule" | "llm";
};

export type LlmStatus = {
  enabled: boolean;
  provider: string;
  model: string;
  base_url: string;
  mode_label: string;
};
