from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

import pandas as pd

from .llm import get_llm_status, maybe_generate_llm_answer


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CURRENT_UPLOAD_PATH = DATA_DIR / "current_upload.xlsx"

STANDARD_COLUMNS = {
    "lead_id": "",
    "created_at": None,
    "region": "未分区",
    "city": "未知城市",
    "store": "未知门店",
    "channel": "其他线上",
    "owner_name": "未分配",
    "owner_role": "CA",
    "lead_level": "B",
    "duplicate_flag": False,
    "ai_invalid_flag": False,
    "first_contact_at": None,
    "first_contact_duration_sec": 0,
    "first_wechat_at": None,
    "first_visit_at": None,
    "second_visit_at": None,
    "test_drive_at": None,
    "deal_at": None,
    "invoice_verified_at": None,
    "lost_at": None,
    "lost_reason_primary": "",
    "revived_flag": False,
    "follow_up_count": 0,
    "last_follow_up_at": None,
    "customer_note": "",
    "sales_note": "",
    "supplemental_revenue_amount": 0.0,
    "supplemental_revenue_type": "",
}

ONLINE_30M_CHANNELS = {"新媒体", "垂媒集采"}
ONLINE_60M_CHANNELS = {"其他线上"}
OFFLINE_CHANNELS = {"线下活动", "线下"}
HIGH_VALUE_LEVELS = {"H", "A"}
ROLES = {"GM", "SM", "CA"}
ROLE_LABELS = {
    "GM": "总经理",
    "SM": "销售经理",
    "CA": "销售顾问",
}
KPI_TARGETS = {
    "connect_24h_rate": {"label": "24H接通率", "target": 0.8, "direction": "higher"},
    "visit_rate": {"label": "到店率", "target": 0.35, "direction": "higher"},
    "deal_rate": {"label": "成交率", "target": 0.18, "direction": "higher"},
    "wechat_conversion_72h": {"label": "72H加微率", "target": 0.55, "direction": "higher"},
    "overdue_48h_ratio": {"label": "超48H未跟进占比", "target": 0.15, "direction": "lower"},
}
TREND_PERIOD_DAYS = 7
FOLLOW_UP_KEYWORDS = {
    "具体",
    "继续",
    "详细",
    "进一步",
    "再看",
    "分别",
    "这些",
    "那个",
    "那几家",
    "哪些",
}

FIELD_SPECS: dict[str, dict[str, Any]] = {
    "lead_id": {
        "label": "线索ID",
        "required": True,
        "aliases": ["leadid", "线索id", "线索编号", "客户线索id"],
        "description": "一条线索的唯一标识。",
    },
    "created_at": {
        "label": "线索创建时间",
        "required": True,
        "aliases": ["createdat", "创建时间", "线索创建时间", "留资时间", "线索生成时间"],
        "description": "线索被创建或留资的时间。",
    },
    "region": {
        "label": "区域",
        "required": False,
        "aliases": ["大区", "区域名称", "regionname"],
        "description": "华东、华北等经营区域。",
    },
    "city": {
        "label": "城市",
        "required": False,
        "aliases": ["城市名称", "cityname"],
        "description": "线索所属城市。",
    },
    "store": {
        "label": "门店",
        "required": False,
        "aliases": ["门店名称", "店名", "经销商", "dealername"],
        "description": "承接线索的门店或经销商。",
    },
    "channel": {
        "label": "渠道",
        "required": False,
        "aliases": ["投放渠道", "来源渠道", "线索渠道"],
        "description": "新媒体、垂媒、线下活动等来源。",
    },
    "owner_name": {
        "label": "负责人",
        "required": False,
        "aliases": ["顾问姓名", "销售顾问", "跟进人", "负责人姓名"],
        "description": "当前线索负责人。",
    },
    "owner_role": {
        "label": "岗位",
        "required": False,
        "aliases": ["角色", "职位", "岗位名称"],
        "description": "GM / SM / CA 等岗位角色。",
    },
    "lead_level": {
        "label": "线索等级",
        "required": False,
        "aliases": ["客户等级", "意向等级", "线索分级"],
        "description": "H / A / B / C 等线索等级。",
    },
    "duplicate_flag": {
        "label": "重复标记",
        "required": False,
        "aliases": ["是否重复", "重复线索", "物理去重标记"],
        "description": "是否为重复线索。",
    },
    "ai_invalid_flag": {
        "label": "AI无效标记",
        "required": False,
        "aliases": ["是否无效", "无效线索标记", "ai清洗废弃标记"],
        "description": "AI或系统判断是否无效。",
    },
    "first_contact_at": {
        "label": "首次接通时间",
        "required": False,
        "aliases": ["首次联系时间", "首次外呼接通时间", "firstcalltime"],
        "description": "首次接通客户的时间。",
    },
    "first_contact_duration_sec": {
        "label": "首次接通时长(秒)",
        "required": False,
        "aliases": ["首次通话时长", "首次通话秒数", "通话时长秒"],
        "description": "首次接通通话时长，单位秒。",
    },
    "first_wechat_at": {
        "label": "首次加微时间",
        "required": False,
        "aliases": ["加微时间", "首次微信添加时间", "firstwechattime"],
        "description": "客户首次加微的时间。",
    },
    "first_visit_at": {
        "label": "首次到店时间",
        "required": False,
        "aliases": ["到店时间", "首次进店时间", "首次到访时间"],
        "description": "客户首次到店的时间。",
    },
    "second_visit_at": {
        "label": "二次到店时间",
        "required": False,
        "aliases": ["第二次到店时间", "二访时间"],
        "description": "客户第二次到店的时间。",
    },
    "test_drive_at": {
        "label": "试驾时间",
        "required": False,
        "aliases": ["试乘试驾时间", "试驾完成时间"],
        "description": "客户试驾的时间。",
    },
    "deal_at": {
        "label": "成交时间",
        "required": False,
        "aliases": ["开票时间", "成交日期", "成交时间点"],
        "description": "线索成交或开票时间。",
    },
    "invoice_verified_at": {
        "label": "发票验真时间",
        "required": False,
        "aliases": ["验真时间", "交车验真时间"],
        "description": "交车阶段发票验真时间。",
    },
    "lost_at": {
        "label": "战败时间",
        "required": False,
        "aliases": ["战败日期", "流失时间", "losttime"],
        "description": "线索战败或流失时间。",
    },
    "lost_reason_primary": {
        "label": "战败一级原因",
        "required": False,
        "aliases": ["战败原因", "流失原因", "一级战败原因"],
        "description": "价格、竞品、时效等战败归因。",
    },
    "revived_flag": {
        "label": "挽回标记",
        "required": False,
        "aliases": ["是否挽回", "战败挽回标记"],
        "description": "线索战败后是否成功挽回。",
    },
    "follow_up_count": {
        "label": "跟进次数",
        "required": False,
        "aliases": ["外呼次数", "跟进动作次数"],
        "description": "累计跟进或外呼次数。",
    },
    "last_follow_up_at": {
        "label": "最近跟进时间",
        "required": False,
        "aliases": ["最后跟进时间", "最近外呼时间", "lastfollowuptime"],
        "description": "最近一次跟进动作发生时间。",
    },
    "customer_note": {
        "label": "客户备注",
        "required": False,
        "aliases": ["客户备注", "客户需求", "客户说明", "跟进备注", "客户留言"],
        "description": "客户侧需求、顾虑或说明。",
    },
    "sales_note": {
        "label": "销售备注",
        "required": False,
        "aliases": ["销售备注", "顾问备注", "跟进记录", "销售说明"],
        "description": "销售顾问填写的跟进记录或判断。",
    },
    "supplemental_revenue_amount": {
        "label": "其他收入金额",
        "required": False,
        "aliases": ["其他收入", "附加收入", "非整车收入", "精品收入", "保险收入"],
        "description": "除整车成交外产生的其他收入金额。",
    },
    "supplemental_revenue_type": {
        "label": "其他收入类型",
        "required": False,
        "aliases": ["收入类型", "附加收入类型", "非整车收入类型", "精品类型"],
        "description": "例如保险、精品、延保、上牌等其他收入类型。",
    },
}

METRIC_REQUIREMENTS = {
    "net_valid_leads": {
        "label": "净有效线索量",
        "fields": ["lead_id", "created_at", "duplicate_flag", "ai_invalid_flag"],
    },
    "connect_24h_rate": {
        "label": "24H接通率",
        "fields": ["lead_id", "created_at", "first_contact_at", "first_contact_duration_sec"],
    },
    "wechat_conversion_72h": {
        "label": "72H加微转化率",
        "fields": ["lead_id", "created_at", "first_wechat_at"],
    },
    "visit_rate": {
        "label": "到店率",
        "fields": ["lead_id", "created_at", "first_visit_at"],
    },
    "test_drive_rate": {
        "label": "试驾率",
        "fields": ["lead_id", "first_visit_at", "test_drive_at"],
    },
    "deal_rate": {
        "label": "成交率",
        "fields": ["lead_id", "created_at", "deal_at"],
    },
    "loss_rate": {
        "label": "战败率",
        "fields": ["lead_id", "created_at", "lost_at"],
    },
    "supplemental_revenue_summary": {
        "label": "其他收入分析",
        "fields": ["lead_id", "supplemental_revenue_amount"],
    },
    "note_insights": {
        "label": "备注洞察",
        "fields": ["customer_note"],
    },
}


@dataclass
class AnalysisContext:
    dataset: pd.DataFrame
    filtered: pd.DataFrame
    filters: dict[str, str]


def list_field_specs() -> list[dict[str, Any]]:
    return [
        {
            "field": field,
            "label": spec["label"],
            "required": spec["required"],
            "aliases": spec["aliases"],
            "description": spec["description"],
        }
        for field, spec in FIELD_SPECS.items()
    ]


def read_uploaded_dataframe(file_path: Path) -> pd.DataFrame:
    return pd.read_excel(file_path)


def build_upload_artifacts(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw_columns = [str(column).strip() for column in raw_df.columns]
    mapping_result = infer_column_mapping(raw_columns)
    renamed_df = raw_df.rename(columns=mapping_result["rename_map"])
    normalized_df = normalize_dataframe(renamed_df)
    report = build_upload_report(raw_columns, mapping_result)
    return normalized_df, report


def build_sample_dataset() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    sample_rows = [
        ("L001", "2026-06-01 09:00", "华东", "上海", "浦东店", "新媒体", "陈晨", "CA", "H", False, False, "2026-06-01 09:20", 180, "2026-06-01 12:00", "2026-06-03 13:00", "2026-06-08 15:00", "2026-06-03 14:30", "2026-06-15 10:00", "2026-06-18 10:00", None, "", False, 5, "2026-06-11 10:00"),
        ("L002", "2026-06-01 10:00", "华东", "上海", "浦东店", "新媒体", "陈晨", "CA", "A", False, False, "2026-06-01 10:50", 62, "2026-06-02 10:00", "2026-06-05 11:00", None, None, None, None, None, "", False, 3, "2026-06-04 12:00"),
        ("L003", "2026-06-02 11:00", "华东", "苏州", "园区店", "其他线上", "林峰", "CA", "B", False, False, "2026-06-03 09:00", 40, None, None, None, None, None, None, "2026-06-20 18:00", "价格", False, 2, "2026-06-10 09:00"),
        ("L004", "2026-06-02 11:30", "华东", "苏州", "园区店", "垂媒集采", "林峰", "CA", "H", False, False, "2026-06-02 13:10", 90, "2026-06-02 15:00", "2026-06-04 14:00", "2026-06-10 15:00", "2026-06-04 14:40", "2026-06-16 11:00", "2026-06-18 09:00", None, "", False, 4, "2026-06-11 10:00"),
        ("L005", "2026-06-03 15:00", "华北", "北京", "朝阳店", "线下活动", "赵琳", "CA", "A", False, False, "2026-06-04 12:00", 25, None, None, None, None, None, None, "2026-06-22 13:00", "竞品", False, 2, "2026-06-08 18:00"),
        ("L006", "2026-06-03 16:00", "华北", "北京", "朝阳店", "新媒体", "赵琳", "CA", "B", False, False, "2026-06-03 16:15", 120, "2026-06-03 18:00", "2026-06-06 10:30", None, "2026-06-06 11:00", None, None, None, "", False, 6, "2026-06-14 09:30"),
        ("L007", "2026-06-04 10:00", "华北", "天津", "滨海店", "其他线上", "吴昊", "CA", "C", False, True, None, 0, None, None, None, None, None, None, None, "", False, 0, None),
        ("L008", "2026-06-04 10:30", "华南", "广州", "天河店", "垂媒集采", "黄璐", "CA", "H", False, False, "2026-06-04 10:55", 210, "2026-06-04 13:00", "2026-06-05 15:30", "2026-06-12 16:00", "2026-06-05 16:00", "2026-06-17 10:00", "2026-06-20 15:00", None, "", False, 7, "2026-06-15 17:00"),
        ("L009", "2026-06-05 09:00", "华南", "深圳", "南山店", "新媒体", "黄璐", "CA", "A", False, False, "2026-06-07 09:30", 45, None, None, None, None, None, None, "2026-06-21 15:00", "时效", False, 1, "2026-06-07 09:30"),
        ("L010", "2026-06-05 09:20", "华南", "深圳", "南山店", "线下活动", "李博", "SM", "B", False, False, "2026-06-05 12:00", 32, "2026-06-06 09:00", "2026-06-08 11:30", None, None, None, None, "2026-06-24 19:00", "服务", False, 3, "2026-06-12 10:00"),
        ("L011", "2026-06-06 11:00", "西南", "成都", "高新店", "新媒体", "刘洋", "CA", "H", False, False, "2026-06-06 11:18", 260, "2026-06-06 15:00", "2026-06-07 14:00", None, "2026-06-07 14:20", "2026-06-18 11:00", "2026-06-20 11:00", None, "", False, 5, "2026-06-13 11:00"),
        ("L012", "2026-06-06 14:00", "西南", "重庆", "渝北店", "其他线上", "刘洋", "CA", "B", False, False, None, 0, None, None, None, None, None, None, "2026-06-26 11:00", "产品", False, 1, None),
        ("L013", "2026-06-07 10:00", "华东", "上海", "浦东店", "新媒体", "陈晨", "CA", "H", False, False, "2026-06-07 10:25", 86, "2026-06-07 13:00", "2026-06-09 09:30", None, "2026-06-09 10:00", None, None, None, "", False, 4, "2026-06-12 13:00"),
        ("L014", "2026-06-07 10:20", "华北", "北京", "朝阳店", "新媒体", "赵琳", "CA", "A", True, False, "2026-06-07 10:42", 55, None, None, None, None, None, None, None, "", False, 1, "2026-06-07 10:42"),
        ("L015", "2026-06-08 09:10", "华南", "广州", "天河店", "其他线上", "黄璐", "CA", "H", False, False, "2026-06-08 10:50", 35, None, "2026-06-12 10:00", None, None, None, None, "2026-06-24 16:00", "价格", True, 5, "2026-06-18 10:00"),
        ("L016", "2026-06-08 11:30", "华南", "广州", "天河店", "新媒体", "李博", "SM", "B", False, False, "2026-06-08 11:40", 120, "2026-06-08 14:00", "2026-06-10 16:00", None, None, None, None, None, "", False, 4, "2026-06-16 16:00"),
        ("L017", "2026-06-09 10:00", "西南", "成都", "高新店", "垂媒集采", "刘洋", "CA", "A", False, False, "2026-06-09 12:10", 75, "2026-06-10 09:00", None, None, None, None, None, "2026-06-25 13:00", "竞品", False, 3, "2026-06-12 09:00"),
        ("L018", "2026-06-10 15:00", "华北", "天津", "滨海店", "线下活动", "吴昊", "CA", "B", False, False, "2026-06-11 08:30", 95, None, "2026-06-14 14:00", None, None, None, None, None, "", False, 2, "2026-06-14 14:00"),
        ("L019", "2026-06-10 16:00", "华东", "杭州", "滨江店", "其他线上", "林峰", "CA", "A", False, False, "2026-06-12 18:00", 38, None, None, None, None, None, None, "2026-06-26 10:00", "价格", False, 1, "2026-06-12 18:00"),
        ("L020", "2026-06-11 09:30", "华东", "杭州", "滨江店", "新媒体", "林峰", "CA", "H", False, False, "2026-06-11 09:55", 150, "2026-06-11 12:00", "2026-06-13 11:00", None, "2026-06-13 11:30", "2026-06-19 09:00", "2026-06-22 09:00", None, "", False, 6, "2026-06-16 09:00"),
        ("L021", "2026-06-12 10:00", "华北", "北京", "朝阳店", "新媒体", "赵琳", "CA", "H", False, False, "2026-06-12 14:30", 24, None, None, None, None, None, None, "2026-06-25 19:00", "时效", False, 1, "2026-06-12 14:30"),
        ("L022", "2026-06-12 11:00", "华南", "深圳", "南山店", "垂媒集采", "黄璐", "CA", "A", False, False, "2026-06-12 11:20", 130, "2026-06-12 15:00", "2026-06-13 16:00", None, "2026-06-13 16:40", "2026-06-21 14:00", "2026-06-23 10:00", None, "", False, 5, "2026-06-18 18:00"),
        ("L023", "2026-06-13 13:00", "西南", "重庆", "渝北店", "其他线上", "刘洋", "CA", "C", False, False, None, 0, None, None, None, None, None, None, "2026-06-26 18:00", "时效", False, 0, None),
        ("L024", "2026-06-13 14:00", "华东", "苏州", "园区店", "线下活动", "林峰", "CA", "B", False, False, "2026-06-14 11:00", 80, "2026-06-15 09:00", "2026-06-18 10:00", None, None, None, None, "2026-06-27 09:00", "竞品", False, 2, "2026-06-18 10:00"),
    ]

    for row in sample_rows:
        rows.append(
            dict(zip(STANDARD_COLUMNS.keys(), row, strict=False))
        )

    df = pd.DataFrame(rows)
    df["customer_note"] = [
        "已到店，关注金融方案和上牌效率",
        "家庭商量中，月底再决定",
        "对比竞品，主要压价格",
        "客户认可配置，但要求置换评估",
        "暂不成交，先看竞品活动",
        "愿意试驾，已咨询保险与贷款",
        "",
        "成交前先做精品加装和保险打包",
        "客户表示暂缓购车，但愿意做延保咨询",
        "虽然未成交整车，但已产生上牌服务收入",
        "试驾满意，月底可能签单",
        "客户预算不足，先保留联系",
        "客户偏好现车，接受金融方案",
        "",
        "客户虽然未下单，但已先做贴膜与装潢",
        "待复访，已加微沟通",
        "客户在比较同级竞品，关注置换补贴",
        "客户先到店看车，短期不试驾",
        "客户关注价格与交付周期",
        "成交确认，后续可能追加精品",
        "客户反馈响应慢，影响意向",
        "成交后附带保险收入",
        "客户暂无购车计划，但保留售后机会",
        "客户到店后未成交，仍可能购买精品",
    ]
    df["sales_note"] = [
        "高意向，建议优先跟进",
        "需要家庭决策，保持每周回访",
        "价格敏感，建议给竞品对比话术",
        "可推进置换和金融联动",
        "竞品冲击大，需政策支持",
        "加微后互动不错，适合邀约",
        "",
        "精品打包方案已通过",
        "客户不急于整车成交，但保险可先成交",
        "非整车收入已确认入账",
        "本周重点成交候选",
        "低意向，先维护",
        "现车优势明显",
        "",
        "未成交整车，但精品收入可计入增收",
        "可继续推进二次到店",
        "建议置换顾问介入",
        "需要店总协同促单",
        "价格审批还没放开",
        "成交后追加精品概率高",
        "首呼偏晚，需要复盘",
        "已成交并转保险业务",
        "保养套餐可后续转化",
        "店内活动可继续触达",
    ]
    df["supplemental_revenue_amount"] = [
        0,
        0,
        0,
        0,
        0,
        1200,
        0,
        6800,
        900,
        1500,
        0,
        0,
        0,
        0,
        2600,
        0,
        0,
        0,
        0,
        3200,
        0,
        4500,
        800,
        1200,
    ]
    df["supplemental_revenue_type"] = [
        "",
        "",
        "",
        "",
        "",
        "保险",
        "",
        "精品加装",
        "延保",
        "上牌服务",
        "",
        "",
        "",
        "",
        "贴膜装潢",
        "",
        "",
        "",
        "",
        "精品加装",
        "",
        "保险",
        "保养套餐",
        "精品加装",
    ]
    return normalize_dataframe(df)


def normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()

    for column, default in STANDARD_COLUMNS.items():
        if column not in normalized.columns:
            normalized[column] = default

    normalized = normalized[list(STANDARD_COLUMNS.keys())]

    datetime_columns = [
        "created_at",
        "first_contact_at",
        "first_wechat_at",
        "first_visit_at",
        "second_visit_at",
        "test_drive_at",
        "deal_at",
        "invoice_verified_at",
        "lost_at",
        "last_follow_up_at",
    ]
    for column in datetime_columns:
        normalized[column] = pd.to_datetime(normalized[column], errors="coerce")

    int_columns = ["first_contact_duration_sec", "follow_up_count"]
    for column in int_columns:
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce").fillna(0).astype(int)

    normalized["supplemental_revenue_amount"] = (
        pd.to_numeric(normalized["supplemental_revenue_amount"], errors="coerce")
        .fillna(0.0)
        .astype(float)
    )

    bool_columns = ["duplicate_flag", "ai_invalid_flag", "revived_flag"]
    for column in bool_columns:
        normalized[column] = normalized[column].apply(_to_bool)

    normalized["lead_id"] = normalized["lead_id"].astype(str)
    normalized["owner_role"] = normalized["owner_role"].astype(str).str.upper().where(
        normalized["owner_role"].astype(str).str.upper().isin(ROLES), "CA"
    )
    normalized["lead_level"] = normalized["lead_level"].astype(str).str.upper().fillna("B")
    normalized["region"] = normalized["region"].fillna("未分区").astype(str)
    normalized["store"] = normalized["store"].fillna("未知门店").astype(str)
    normalized["channel"] = normalized["channel"].fillna("其他线上").astype(str)
    normalized["lost_reason_primary"] = normalized["lost_reason_primary"].fillna("").astype(str)
    normalized["customer_note"] = normalized["customer_note"].fillna("").astype(str)
    normalized["sales_note"] = normalized["sales_note"].fillna("").astype(str)
    normalized["supplemental_revenue_type"] = normalized["supplemental_revenue_type"].fillna("").astype(str)
    return normalized


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "是"}


def normalize_column_name(value: str) -> str:
    lowered = str(value).strip().lower()
    return re.sub(r"[\s_\-\(\)\[\]{}:：/\\]+", "", lowered)


def infer_column_mapping(raw_columns: list[str]) -> dict[str, Any]:
    normalized_standard = {
        normalize_column_name(field): field for field in STANDARD_COLUMNS.keys()
    }
    normalized_aliases: dict[str, str] = {}
    for field, spec in FIELD_SPECS.items():
        for alias in spec["aliases"]:
            normalized_aliases[normalize_column_name(alias)] = field

    chosen: dict[str, dict[str, Any]] = {}
    conflicts: list[dict[str, Any]] = []

    for source_column in raw_columns:
        normalized = normalize_column_name(source_column)
        matched_field = None
        confidence = "none"
        score = 0
        if normalized in normalized_standard:
            matched_field = normalized_standard[normalized]
            confidence = "exact"
            score = 2
        elif normalized in normalized_aliases:
            matched_field = normalized_aliases[normalized]
            confidence = "alias"
            score = 1

        if not matched_field:
            continue

        existing = chosen.get(matched_field)
        candidate = {
            "standard_field": matched_field,
            "source_column": source_column,
            "confidence": confidence,
            "score": score,
        }

        if existing is None or score > existing["score"]:
            if existing is not None:
                conflicts.append(
                    {
                        "standard_field": matched_field,
                        "kept": source_column,
                        "ignored": existing["source_column"],
                    }
                )
            chosen[matched_field] = candidate
        else:
            conflicts.append(
                {
                    "standard_field": matched_field,
                    "kept": existing["source_column"],
                    "ignored": source_column,
                }
            )

    mapped_fields = sorted(chosen.values(), key=lambda item: item["standard_field"])
    rename_map = {
        item["source_column"]: item["standard_field"] for item in mapped_fields
    }
    return {
        "mapped_fields": mapped_fields,
        "rename_map": rename_map,
        "conflicts": conflicts,
    }


def build_upload_report(
    raw_columns: list[str], mapping_result: dict[str, Any]
) -> dict[str, Any]:
    mapped_fields = mapping_result["mapped_fields"]
    mapped_field_names = {item["standard_field"] for item in mapped_fields}
    missing_required = [
        {"field": field, "label": spec["label"]}
        for field, spec in FIELD_SPECS.items()
        if spec["required"] and field not in mapped_field_names
    ]
    missing_optional = [
        {"field": field, "label": spec["label"]}
        for field, spec in FIELD_SPECS.items()
        if not spec["required"] and field not in mapped_field_names
    ]
    mapped_source_columns = {item["source_column"] for item in mapped_fields}
    unmapped_columns = [
        column for column in raw_columns if column not in mapped_source_columns
    ]

    metrics_ready = []
    for metric_key, spec in METRIC_REQUIREMENTS.items():
        missing_fields = [
            field for field in spec["fields"] if field not in mapped_field_names
        ]
        metrics_ready.append(
            {
                "metric": metric_key,
                "label": spec["label"],
                "ready": len(missing_fields) == 0,
                "missing_fields": missing_fields,
            }
        )

    warnings: list[str] = []
    if missing_required:
        labels = "、".join(item["label"] for item in missing_required)
        warnings.append(f"缺少必填字段：{labels}。")
    if mapping_result["conflicts"]:
        warnings.append("存在多个原始列被识别成同一标准字段，系统已保留置信度更高的列。")
    if unmapped_columns:
        warnings.append("部分原始列未识别到标准字段，当前版本会忽略这些列。")

    recommended_actions: list[str] = []
    if missing_required:
        recommended_actions.append("先补齐线索ID和创建时间，再进行正式导入。")
    if any(not item["ready"] for item in metrics_ready):
        recommended_actions.append("补齐跟进、到店、成交相关字段后，可以解锁更多分析指标。")
    if not recommended_actions:
        recommended_actions.append("字段已基本满足第一版分析要求，可以直接进入趋势、漏斗和归因分析。")

    return {
        "can_import": len(missing_required) == 0,
        "raw_columns": raw_columns,
        "mapped_fields": [
            {
                "standard_field": item["standard_field"],
                "standard_label": FIELD_SPECS[item["standard_field"]]["label"],
                "source_column": item["source_column"],
                "confidence": item["confidence"],
                "required": FIELD_SPECS[item["standard_field"]]["required"],
            }
            for item in mapped_fields
        ],
        "missing_required_fields": missing_required,
        "missing_optional_fields": missing_optional,
        "unmapped_columns": unmapped_columns,
        "warnings": warnings,
        "metric_availability": metrics_ready,
        "recommended_actions": recommended_actions,
    }


def persist_dataset(df: pd.DataFrame) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_excel(CURRENT_UPLOAD_PATH, index=False)


def load_active_dataset() -> pd.DataFrame:
    if CURRENT_UPLOAD_PATH.exists():
        df = pd.read_excel(CURRENT_UPLOAD_PATH)
        return normalize_dataframe(df)
    sample = build_sample_dataset()
    persist_dataset(sample)
    return sample


def load_uploaded_dataframe(file_path: Path) -> pd.DataFrame:
    return normalize_dataframe(read_uploaded_dataframe(file_path))


def apply_filters(df: pd.DataFrame, filters: dict[str, str]) -> pd.DataFrame:
    filtered = df.copy()
    for field in ("region", "channel", "owner_role", "store"):
        value = filters.get(field)
        if value:
            filtered = filtered[filtered[field] == value]
    return filtered


def create_context(filters: dict[str, str] | None = None) -> AnalysisContext:
    filters = filters or {}
    dataset = load_active_dataset()
    filtered = apply_filters(dataset, filters)
    return AnalysisContext(dataset=dataset, filtered=filtered, filters=filters)


def compute_overview(context: AnalysisContext) -> dict[str, Any]:
    df = context.filtered
    overall = context.dataset
    overall_metrics = calculate_metrics(overall)
    metrics = calculate_metrics(df)
    comparison = calculate_comparison(metrics, overall_metrics)
    trend = build_time_trend(df)
    period_comparison = build_period_comparison(df)
    funnel = build_funnel(df)
    attribution = build_attribution(df)
    qualitative = build_qualitative_insights(df)
    diagnosis = diagnose_segment(df, overall_metrics)
    action_cards = build_action_cards(
        df=df,
        metrics=metrics,
        overall_metrics=overall_metrics,
        funnel=funnel,
        attribution=attribution,
        qualitative=qualitative,
    )
    weekly_focus = build_weekly_focus(action_cards)
    signals = build_signal_metrics(metrics)
    opportunities = build_opportunity_pool(df, qualitative)
    executive_brief = build_executive_brief(
        signals=signals,
        opportunities=opportunities,
        action_cards=action_cards,
        attribution=attribution,
        qualitative=qualitative,
    )
    role_views = build_role_views(
        df=df,
        metrics=metrics,
        attribution=attribution,
        funnel=funnel,
        qualitative=qualitative,
        action_cards=action_cards,
    )

    return {
        "filters": context.filters,
        "record_count": int(len(df)),
        "metrics": metrics,
        "comparison": comparison,
        "trend": trend,
        "period_comparison": period_comparison,
        "funnel": funnel,
        "attribution": attribution,
        "qualitative": qualitative,
        "role_views": role_views,
        "action_cards": action_cards,
        "weekly_focus": weekly_focus,
        "signals": signals,
        "opportunities": opportunities,
        "executive_brief": executive_brief,
        "breakdowns": {
            "region": build_breakdown(df, "region"),
            "channel": build_breakdown(df, "channel"),
            "role": build_breakdown(df, "owner_role"),
            "store": build_breakdown(df, "store", limit=5),
        },
        "diagnosis": diagnosis,
    }


def calculate_metrics(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "total_leads": 0,
            "net_valid_leads": 0,
            "high_value_lead_ratio": 0.0,
            "connect_24h_count": 0,
            "connect_24h_rate": 0.0,
            "connect_2d_rate": 0.0,
            "wechat_count": 0,
            "wechat_conversion_72h": 0.0,
            "sla_timely_rate": 0.0,
            "visit_count": 0,
            "visit_rate": 0.0,
            "test_drive_count": 0,
            "test_drive_rate": 0.0,
            "deal_count": 0,
            "deal_rate": 0.0,
            "loss_count": 0,
            "loss_rate": 0.0,
            "overdue_48h_ratio": 0.0,
            "supplemental_revenue_total": 0.0,
            "supplemental_revenue_lead_count": 0,
            "top_loss_reasons": [],
        }

    total_leads = len(df)
    stages = derive_stage_frames(df)
    net_valid = stages["net_valid"]
    connected_24h = stages["connected_24h"]
    connected_2d = stages["connected_2d"]
    added_wechat = stages["wechat_72h"]
    visited = stages["visited"]
    tested = stages["tested"]
    deals = stages["deals"]
    losses = stages["losses"]
    net_valid_count = len(net_valid)

    active_pool = net_valid[net_valid["deal_at"].isna() & net_valid["lost_at"].isna()]
    overdue = active_pool[
        active_pool["last_follow_up_at"].notna()
        & ((pd.Timestamp("2026-06-30") - active_pool["last_follow_up_at"]).dt.total_seconds() > 48 * 3600)
    ]

    top_loss_reasons = (
        losses["lost_reason_primary"]
        .replace("", pd.NA)
        .dropna()
        .value_counts()
        .head(3)
        .rename_axis("reason")
        .reset_index(name="count")
        .to_dict("records")
    )

    return {
        "total_leads": total_leads,
        "net_valid_leads": net_valid_count,
        "high_value_lead_ratio": safe_rate(net_valid["lead_level"].isin(HIGH_VALUE_LEVELS).sum(), net_valid_count),
        "connect_24h_count": len(connected_24h),
        "connect_24h_rate": safe_rate(len(connected_24h), net_valid_count),
        "connect_2d_rate": safe_rate(len(connected_2d), net_valid_count),
        "wechat_count": len(added_wechat),
        "wechat_conversion_72h": safe_rate(len(added_wechat), net_valid_count),
        "sla_timely_rate": compute_sla_rate(net_valid),
        "visit_count": len(visited),
        "visit_rate": safe_rate(len(visited), net_valid_count),
        "test_drive_count": len(tested),
        "test_drive_rate": safe_rate(len(tested), max(len(visited), 1)),
        "deal_count": len(deals),
        "deal_rate": safe_rate(len(deals), net_valid_count),
        "loss_count": len(losses),
        "loss_rate": safe_rate(len(losses), net_valid_count),
        "overdue_48h_ratio": safe_rate(len(overdue), len(active_pool)),
        "supplemental_revenue_total": round(float(net_valid["supplemental_revenue_amount"].sum()), 2),
        "supplemental_revenue_lead_count": int((net_valid["supplemental_revenue_amount"] > 0).sum()),
        "top_loss_reasons": top_loss_reasons,
    }


def build_qualitative_insights(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "has_note_data": False,
            "supplemental_revenue_total": 0.0,
            "supplemental_revenue_lead_count": 0,
            "non_deal_revenue_lead_count": 0,
            "top_revenue_types": [],
            "note_signals": [],
            "summary": "当前没有可分析的备注或其他收入信息。",
        }

    net_valid = df[~df["duplicate_flag"] & ~df["ai_invalid_flag"]].copy()
    note_series = (
        net_valid["customer_note"].fillna("")
        + " "
        + net_valid["sales_note"].fillna("")
    ).str.strip()
    has_note_data = note_series.ne("").any()

    revenue_df = net_valid[net_valid["supplemental_revenue_amount"] > 0].copy()
    non_deal_revenue = revenue_df[revenue_df["deal_at"].isna()]

    top_revenue_types = (
        revenue_df[revenue_df["supplemental_revenue_type"].str.strip() != ""]
        .groupby("supplemental_revenue_type", as_index=False)
        .agg(
            amount=("supplemental_revenue_amount", "sum"),
            lead_count=("lead_id", "count"),
        )
        .sort_values("amount", ascending=False)
        .head(3)
        .to_dict("records")
    )

    signal_keywords = {
        "价格敏感": ["价格", "优惠", "预算", "太贵", "报价"],
        "金融方案": ["金融", "贷款", "分期", "首付", "月供"],
        "置换机会": ["置换", "旧车", "二手车"],
        "精品/保险增收": ["精品", "贴膜", "保险", "延保", "保养", "上牌", "装潢"],
        "观望待定": ["月底", "下月", "考虑", "观望", "再联系", "家庭商量"],
        "竞品比较": ["竞品", "对比", "同级", "友商"],
    }

    note_signals: list[dict[str, Any]] = []
    notes_list = note_series.tolist()
    for label, keywords in signal_keywords.items():
        count = sum(1 for note in notes_list if note and any(keyword in note for keyword in keywords))
        if count > 0:
            note_signals.append({"label": label, "count": count})
    note_signals.sort(key=lambda item: item["count"], reverse=True)

    revenue_total = round(float(revenue_df["supplemental_revenue_amount"].sum()), 2)
    revenue_lead_count = int(len(revenue_df))
    non_deal_revenue_count = int(len(non_deal_revenue))

    summary_parts: list[str] = []
    if revenue_lead_count > 0:
        summary_parts.append(
            f"当前有 {revenue_lead_count} 条线索产生其他收入，合计 {revenue_total:.0f} 元。"
        )
    if non_deal_revenue_count > 0:
        summary_parts.append(
            f"其中 {non_deal_revenue_count} 条线索虽然未成交整车，但已经产生附加收入。"
        )
    if note_signals:
        summary_parts.append(
            f"备注里最常见的信号是“{note_signals[0]['label']}”，共出现 {note_signals[0]['count']} 次。"
        )
    if not summary_parts:
        summary_parts.append("当前备注和其他收入字段较少，暂未形成明显补充洞察。")

    return {
        "has_note_data": bool(has_note_data or revenue_lead_count > 0),
        "supplemental_revenue_total": revenue_total,
        "supplemental_revenue_lead_count": revenue_lead_count,
        "non_deal_revenue_lead_count": non_deal_revenue_count,
        "top_revenue_types": top_revenue_types,
        "note_signals": note_signals[:5],
        "summary": " ".join(summary_parts),
    }


def derive_stage_frames(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    net_valid = df[~df["duplicate_flag"] & ~df["ai_invalid_flag"]].copy()
    connected_24h = net_valid[mask_connected_within_hours(net_valid, 24)]
    connected_2d = net_valid[mask_connected_within_hours(net_valid, 48)]
    wechat_72h = net_valid[mask_wechat_within_hours(net_valid, 72)]
    visited = net_valid[net_valid["first_visit_at"].notna()]
    tested = net_valid[net_valid["test_drive_at"].notna()]
    deals = net_valid[net_valid["deal_at"].notna()]
    losses = net_valid[net_valid["lost_at"].notna()]

    funnel_connected = connected_24h
    funnel_wechat = funnel_connected[mask_wechat_within_hours(funnel_connected, 72)]
    funnel_visit = funnel_wechat[funnel_wechat["first_visit_at"].notna()]
    funnel_test = funnel_visit[funnel_visit["test_drive_at"].notna()]
    funnel_deal = funnel_test[funnel_test["deal_at"].notna()]

    return {
        "net_valid": net_valid,
        "connected_24h": connected_24h,
        "connected_2d": connected_2d,
        "wechat_72h": wechat_72h,
        "visited": visited,
        "tested": tested,
        "deals": deals,
        "losses": losses,
        "funnel_connected": funnel_connected,
        "funnel_wechat": funnel_wechat,
        "funnel_visit": funnel_visit,
        "funnel_test": funnel_test,
        "funnel_deal": funnel_deal,
    }


def mask_connected_within_hours(df: pd.DataFrame, hours: int) -> pd.Series:
    diff_seconds = (df["first_contact_at"] - df["created_at"]).dt.total_seconds()
    return (
        (df["first_contact_duration_sec"] >= 5)
        & diff_seconds.le(hours * 3600)
        & diff_seconds.ge(0)
    )


def mask_wechat_within_hours(df: pd.DataFrame, hours: int) -> pd.Series:
    diff_seconds = (df["first_wechat_at"] - df["created_at"]).dt.total_seconds()
    return (
        df["first_wechat_at"].notna()
        & diff_seconds.le(hours * 3600)
        & diff_seconds.ge(0)
    )


def build_funnel(df: pd.DataFrame) -> dict[str, Any]:
    stages = derive_stage_frames(df)
    stage_specs = [
        ("net_valid", "净有效线索", stages["net_valid"]),
        ("connected_24h", "24H接通", stages["funnel_connected"]),
        ("wechat_72h", "72H加微", stages["funnel_wechat"]),
        ("visit", "首次到店", stages["funnel_visit"]),
        ("test_drive", "试乘试驾", stages["funnel_test"]),
        ("deal", "成交", stages["funnel_deal"]),
    ]

    base_count = len(stages["net_valid"])
    previous_count = base_count
    stage_rows: list[dict[str, Any]] = []
    bottleneck: dict[str, Any] | None = None
    previous_label = "净有效线索"

    for index, (key, label, frame) in enumerate(stage_specs):
        count = len(frame)
        drop_count = 0 if index == 0 else max(previous_count - count, 0)
        rate_to_previous = 1.0 if index == 0 else safe_rate(count, previous_count)
        row = {
            "key": key,
            "label": label,
            "count": count,
            "rate_to_base": safe_rate(count, base_count),
            "rate_to_previous": rate_to_previous,
            "drop_count": drop_count,
        }
        stage_rows.append(row)

        if index > 0:
            drop_rate = 1 - rate_to_previous
            if bottleneck is None or drop_count > bottleneck["lost_count"]:
                bottleneck = {
                    "from_stage": previous_label,
                    "to_stage": label,
                    "lost_count": drop_count,
                    "drop_rate": round(drop_rate, 4),
                    "message": f"{previous_label}到{label}这一段流失最多，需要优先排查。",
                }

        previous_count = count
        previous_label = label

    if bottleneck is None:
        bottleneck = {
            "from_stage": "净有效线索",
            "to_stage": "净有效线索",
            "lost_count": 0,
            "drop_rate": 0.0,
            "message": "当前没有明显漏斗断层。",
        }

    metrics = calculate_metrics(df)
    return {
        "stages": stage_rows,
        "bottleneck": bottleneck,
        "outcomes": {
            "deal_count": metrics["deal_count"],
            "loss_count": metrics["loss_count"],
            "deal_rate": metrics["deal_rate"],
            "loss_rate": metrics["loss_rate"],
        },
    }


def build_attribution(df: pd.DataFrame) -> dict[str, Any]:
    baseline = calculate_metrics(df)
    empty_dimension = {"label": "", "rows": [], "weakest_segment": None}
    if df.empty or baseline["net_valid_leads"] == 0:
        return {
            "summary": "当前没有足够数据做归因分析。",
            "baseline": {
                "deal_rate": baseline["deal_rate"],
                "visit_rate": baseline["visit_rate"],
                "connect_24h_rate": baseline["connect_24h_rate"],
                "wechat_conversion_72h": baseline["wechat_conversion_72h"],
            },
            "top_issues": [],
            "dimensions": {
                "region": empty_dimension,
                "channel": empty_dimension,
                "store": empty_dimension,
                "owner_role": empty_dimension,
            },
        }

    dimensions: dict[str, Any] = {}
    top_issues: list[dict[str, Any]] = []

    for dimension in ("region", "channel", "store", "owner_role"):
        rows = build_attribution_rows(df, dimension, baseline)
        label = dimension_label(dimension)
        weakest_segment = rows[0] if rows else None
        dimensions[dimension] = {
            "label": label,
            "rows": rows[:5],
            "weakest_segment": weakest_segment,
        }

        for row in rows:
            if row["contribution_score"] <= 0:
                continue
            top_issues.append(
                {
                    "dimension": dimension,
                    "dimension_label": label,
                    "segment": row["segment"],
                    "contribution_score": row["contribution_score"],
                    "primary_issue": row["primary_issue"],
                    "summary": row["summary"],
                }
            )

    top_issues.sort(key=lambda item: item["contribution_score"], reverse=True)
    summary = (
        f"当前主要拖累来自{top_issues[0]['dimension_label']}"
        f"{top_issues[0]['segment']}，核心问题是{top_issues[0]['primary_issue']}。"
        if top_issues
        else "当前各维度表现接近当前筛选基线，没有明显拖后腿的单一维度。"
    )

    return {
        "summary": summary,
        "baseline": {
            "deal_rate": baseline["deal_rate"],
            "visit_rate": baseline["visit_rate"],
            "connect_24h_rate": baseline["connect_24h_rate"],
            "wechat_conversion_72h": baseline["wechat_conversion_72h"],
        },
        "top_issues": top_issues[:6],
        "dimensions": dimensions,
    }


def build_attribution_rows(
    df: pd.DataFrame, dimension: str, baseline: dict[str, Any]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for value, group in df.groupby(dimension):
        metrics = calculate_metrics(group)
        if metrics["net_valid_leads"] == 0:
            continue

        gaps = {
            "deal_rate_gap": round(metrics["deal_rate"] - baseline["deal_rate"], 4),
            "visit_rate_gap": round(metrics["visit_rate"] - baseline["visit_rate"], 4),
            "connect_24h_rate_gap": round(
                metrics["connect_24h_rate"] - baseline["connect_24h_rate"], 4
            ),
            "wechat_conversion_72h_gap": round(
                metrics["wechat_conversion_72h"] - baseline["wechat_conversion_72h"], 4
            ),
        }

        contribution_score = round(
            max(baseline["deal_rate"] - metrics["deal_rate"], 0)
            * metrics["net_valid_leads"],
            2,
        )
        primary_issue = infer_primary_issue(gaps)
        summary = build_attribution_summary(metrics, baseline, primary_issue)

        rows.append(
            {
                "segment": str(value),
                "net_valid_leads": metrics["net_valid_leads"],
                "deal_rate": metrics["deal_rate"],
                "visit_rate": metrics["visit_rate"],
                "connect_24h_rate": metrics["connect_24h_rate"],
                "wechat_conversion_72h": metrics["wechat_conversion_72h"],
                "deal_rate_gap": gaps["deal_rate_gap"],
                "visit_rate_gap": gaps["visit_rate_gap"],
                "connect_24h_rate_gap": gaps["connect_24h_rate_gap"],
                "wechat_conversion_72h_gap": gaps["wechat_conversion_72h_gap"],
                "contribution_score": contribution_score,
                "primary_issue": primary_issue,
                "summary": summary,
            }
        )

    rows.sort(
        key=lambda item: (item["contribution_score"], -item["deal_rate_gap"]),
        reverse=True,
    )
    return rows


def infer_primary_issue(gaps: dict[str, float]) -> str:
    candidates = {
        "到店承接偏弱": max(-gaps["visit_rate_gap"], 0),
        "24H接通偏弱": max(-gaps["connect_24h_rate_gap"], 0),
        "加微承接偏弱": max(-gaps["wechat_conversion_72h_gap"], 0),
        "成交转化偏弱": max(-gaps["deal_rate_gap"], 0),
    }
    issue, gap = max(candidates.items(), key=lambda item: item[1])
    return issue if gap > 0 else "表现接近基线"


def build_attribution_summary(
    metrics: dict[str, Any], baseline: dict[str, Any], primary_issue: str
) -> str:
    deal_gap = baseline["deal_rate"] - metrics["deal_rate"]
    if deal_gap > 0:
        return (
            f"成交率低于当前基线 {format_pct_points(deal_gap)}，"
            f"主要问题集中在{primary_issue}。"
        )
    return "当前表现接近筛选范围基线，暂无明显拖累。"


def build_time_trend(df: pd.DataFrame, days: int = TREND_PERIOD_DAYS) -> list[dict[str, Any]]:
    if df.empty or df["created_at"].dropna().empty:
        return []

    latest_date = df["created_at"].dropna().max().normalize()
    earliest_date = df["created_at"].dropna().min().normalize()
    start_date = max(earliest_date, latest_date - pd.Timedelta(days=days - 1))
    date_range = pd.date_range(start=start_date, end=latest_date, freq="D")

    rows: list[dict[str, Any]] = []
    for date in date_range:
        group = slice_by_day(df, date)
        metrics = calculate_metrics(group)
        rows.append(
            {
                "label": date.strftime("%m-%d"),
                "date": date.strftime("%Y-%m-%d"),
                "net_valid_leads": metrics["net_valid_leads"],
                "deal_count": metrics["deal_count"],
                "visit_count": metrics["visit_count"],
                "deal_rate": metrics["deal_rate"],
                "visit_rate": metrics["visit_rate"],
                "connect_24h_rate": metrics["connect_24h_rate"],
            }
        )
    return rows


def build_period_comparison(df: pd.DataFrame, days: int = TREND_PERIOD_DAYS) -> dict[str, Any]:
    if df.empty or df["created_at"].dropna().empty:
        empty_metrics = calculate_metrics(df)
        return {
            "window_days": days,
            "current_label": "",
            "previous_label": "",
            "current_metrics": empty_metrics,
            "previous_metrics": empty_metrics,
            "deltas": calculate_comparison(empty_metrics, empty_metrics),
        }

    latest_date = df["created_at"].dropna().max().normalize()
    current_start = latest_date - pd.Timedelta(days=days - 1)
    previous_end = current_start - pd.Timedelta(days=1)
    previous_start = previous_end - pd.Timedelta(days=days - 1)

    current_df = slice_by_range(df, current_start, latest_date)
    previous_df = slice_by_range(df, previous_start, previous_end)
    current_metrics = calculate_metrics(current_df)
    previous_metrics = calculate_metrics(previous_df)

    return {
        "window_days": days,
        "current_label": f"{current_start.strftime('%m-%d')} ~ {latest_date.strftime('%m-%d')}",
        "previous_label": f"{previous_start.strftime('%m-%d')} ~ {previous_end.strftime('%m-%d')}",
        "current_metrics": current_metrics,
        "previous_metrics": previous_metrics,
        "deltas": calculate_comparison(current_metrics, previous_metrics),
    }


def slice_by_day(df: pd.DataFrame, date: pd.Timestamp) -> pd.DataFrame:
    next_day = date + pd.Timedelta(days=1)
    return df[(df["created_at"] >= date) & (df["created_at"] < next_day)]


def slice_by_range(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    range_end = end + pd.Timedelta(days=1)
    return df[(df["created_at"] >= start) & (df["created_at"] < range_end)]


def compute_sla_rate(df: pd.DataFrame) -> float:
    if df.empty:
        return 0.0

    def within_sla(row: pd.Series) -> bool:
        if pd.isna(row["first_contact_at"]) or pd.isna(row["created_at"]):
            return False
        diff_minutes = (row["first_contact_at"] - row["created_at"]).total_seconds() / 60
        channel = row["channel"]
        if channel in ONLINE_30M_CHANNELS:
            return diff_minutes <= 30
        if channel in ONLINE_60M_CHANNELS:
            return diff_minutes <= 60
        if channel in OFFLINE_CHANNELS:
            return diff_minutes <= 24 * 60
        return diff_minutes <= 60

    compliant = df.apply(within_sla, axis=1).sum()
    return safe_rate(int(compliant), len(df))


def safe_rate(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def build_breakdown(df: pd.DataFrame, dimension: str, limit: int = 10) -> list[dict[str, Any]]:
    if df.empty:
        return []

    rows = []
    for value, group in df.groupby(dimension):
        metrics = calculate_metrics(group)
        rows.append(
            {
                "dimension": value,
                "net_valid_leads": metrics["net_valid_leads"],
                "visit_rate": metrics["visit_rate"],
                "deal_rate": metrics["deal_rate"],
                "connect_24h_rate": metrics["connect_24h_rate"],
            }
        )

    rows.sort(key=lambda item: item["deal_rate"], reverse=True)
    return rows[:limit]


def calculate_comparison(segment: dict[str, Any], baseline: dict[str, Any]) -> dict[str, float]:
    comparison_keys = [
        "deal_rate",
        "visit_rate",
        "connect_24h_rate",
        "wechat_conversion_72h",
        "sla_timely_rate",
        "loss_rate",
    ]
    return {key: round(segment[key] - baseline[key], 4) for key in comparison_keys}


def diagnose_segment(df: pd.DataFrame, baseline: dict[str, Any]) -> dict[str, Any]:
    metrics = calculate_metrics(df)
    findings: list[str] = []
    actions: list[str] = []

    if metrics["deal_rate"] < baseline["deal_rate"] - 0.03:
        findings.append("成交转化弱于整体基线，优先检查到店与接通两段漏斗。")
        actions.append("先盯 24H 接通率和邀约到店率最低的门店，避免问题停留在结果层。")
    if metrics["connect_24h_rate"] < baseline["connect_24h_rate"] - 0.05:
        findings.append("24H 首次接通偏弱，说明首呼时效和优先级管理存在问题。")
        actions.append("对新媒体/垂媒线索设置 30 分钟内首呼提醒，并按高价值线索提级。")
    if metrics["wechat_conversion_72h"] < baseline["wechat_conversion_72h"] - 0.05:
        findings.append("加微承接不足，已接通线索没有顺利沉淀到私域。")
        actions.append("要求首通后 30 分钟内发起加微，并统一加微话术。")
    if metrics["loss_rate"] > baseline["loss_rate"] + 0.05 and metrics["top_loss_reasons"]:
        top_reason = metrics["top_loss_reasons"][0]["reason"]
        findings.append(f"战败率偏高，主要损失原因集中在“{top_reason}”。")
        actions.append(f"围绕“{top_reason}”做专项复盘，补充竞品/价格/产品对应话术与策略。")
    if metrics["overdue_48h_ratio"] > 0.3:
        findings.append("超48小时未跟进占比较高，存在明显的执行掉线。")
        actions.append("把沉默线索拉成清单，按门店和顾问下发次日清零任务。")

    if not findings:
        findings.append("当前分组没有明显短板，整体漏斗表现接近总体均值。")
        actions.append("继续保持高价值线索优先跟进，重点提升试驾到成交这一段的效率。")

    return {"findings": findings, "actions": actions}


def build_role_views(
    *,
    df: pd.DataFrame,
    metrics: dict[str, Any],
    attribution: dict[str, Any],
    funnel: dict[str, Any],
    qualitative: dict[str, Any],
    action_cards: list[dict[str, Any]],
) -> dict[str, Any]:
    stages = derive_stage_frames(df)
    open_pool = stages["net_valid"][
        stages["net_valid"]["deal_at"].isna() & stages["net_valid"]["lost_at"].isna()
    ]
    high_value_open = open_pool[open_pool["lead_level"].isin(HIGH_VALUE_LEVELS)]
    weakest_region = attribution["dimensions"]["region"]["weakest_segment"]
    weakest_store = attribution["dimensions"]["store"]["weakest_segment"]
    top_signal = (
        qualitative["note_signals"][0]["label"]
        if qualitative["note_signals"]
        else "暂无明显备注信号"
    )
    first_action_title = action_cards[0]["title"] if action_cards else "先保持当前经营节奏"

    gm_watch_items = [
        attribution["summary"],
        funnel["bottleneck"]["message"],
        f"当前最优先经营动作：{first_action_title}。",
    ]
    if qualitative["supplemental_revenue_total"] > 0:
        gm_watch_items.append(
            f"除整车外，当前还有 {qualitative['supplemental_revenue_total']:.0f} 元其他收入需要纳入经营判断。"
        )

    sm_watch_items = [
        f"当前最大漏斗断层在{funnel['bottleneck']['from_stage']}到{funnel['bottleneck']['to_stage']}。",
        (
            f"门店侧最需要盯的是{weakest_store['segment']}，主要短板是{weakest_store['primary_issue']}。"
            if weakest_store
            else "当前没有明显偏弱门店，可重点复制高转化门店打法。"
        ),
        f"超48小时未跟进占比为 {format_pct(metrics['overdue_48h_ratio'])}。",
    ]

    ca_watch_items = [
        f"当前仍有 {len(high_value_open)} 条高意向未成交线索可以优先推进。",
        f"备注里最常见的客户信号是“{top_signal}”。",
        (
            f"其中 {qualitative['non_deal_revenue_lead_count']} 条线索虽然未成交整车，但仍有二次经营价值。"
            if qualitative["non_deal_revenue_lead_count"] > 0
            else "当前需要优先把高意向和已加微线索继续往到店推进。"
        ),
    ]

    gm = {
        "role": "GM",
        "role_label": "GM",
        "audience_label": "老板 / 总经理视角",
        "summary": "更适合看整体结果、资源投向和需要高层拍板的经营问题。",
        "key_message": (
            f"当前最需要老板干预的是{weakest_region['segment']}所在区域的经营表现，"
            f"核心短板是{weakest_region['primary_issue']}。"
            if weakest_region and weakest_region["contribution_score"] > 0
            else "当前整体没有单一崩点，重点是把主要短板尽快拉回基线。"
        ),
        "focus_metrics": [
            {
                "label": "成交率",
                "value": metrics["deal_rate"],
                "unit": "rate",
                "helper": "先看经营结果是否达标。",
            },
            {
                "label": "战败率",
                "value": metrics["loss_rate"],
                "unit": "rate",
                "helper": "判断损失是否在扩大。",
            },
            {
                "label": "其他收入",
                "value": metrics["supplemental_revenue_total"],
                "unit": "currency",
                "helper": "避免只按整车成交判断价值。",
            },
        ],
        "watch_items": gm_watch_items[:3],
        "recommended_questions": [
            "哪个区域最值得优先干预？",
            "如果本周只抓一件事，应该抓什么？",
            "哪些线索虽然未成交但仍有经营价值？",
        ],
    }

    sm = {
        "role": "SM",
        "role_label": "SM",
        "audience_label": "销售经理视角",
        "summary": "更适合看过程管理、门店执行和本周要落地的动作。",
        "key_message": (
            f"当前销售经理最该盯的是{weakest_store['segment']}，先补{weakest_store['primary_issue']}。"
            if weakest_store and weakest_store["contribution_score"] > 0
            else "当前更适合盯过程指标，把漏斗断层快速补齐。"
        ),
        "focus_metrics": [
            {
                "label": "24H接通率",
                "value": metrics["connect_24h_rate"],
                "unit": "rate",
                "helper": "先看首呼时效是否掉线。",
            },
            {
                "label": "到店率",
                "value": metrics["visit_rate"],
                "unit": "rate",
                "helper": "判断邀约动作是否有效。",
            },
            {
                "label": "超48H未跟进",
                "value": metrics["overdue_48h_ratio"],
                "unit": "rate",
                "helper": "这是执行管理最直观的报警项。",
            },
        ],
        "watch_items": sm_watch_items[:3],
        "recommended_questions": [
            "哪家门店最需要复盘？",
            "漏斗卡点主要出在哪一段？",
            "本周团队优先抓哪三个动作？",
        ],
    }

    ca = {
        "role": "CA",
        "role_label": "CA",
        "audience_label": "销售顾问视角",
        "summary": "更适合看自己该先跟哪些机会、哪些线索最值得救。",
        "key_message": (
            f"当前一线最值得优先跟的是 {len(high_value_open)} 条高意向未成交线索。"
            if len(high_value_open) > 0
            else "当前一线重点是把已接通线索尽快推进到加微和到店。"
        ),
        "focus_metrics": [
            {
                "label": "高意向待推进",
                "value": int(len(high_value_open)),
                "unit": "count",
                "helper": "优先跟 H / A 级未成交线索。",
            },
            {
                "label": "72H加微率",
                "value": metrics["wechat_conversion_72h"],
                "unit": "rate",
                "helper": "反映首通后的承接能力。",
            },
            {
                "label": "未成交但有收入",
                "value": qualitative["non_deal_revenue_lead_count"],
                "unit": "count",
                "helper": "这批线索不能简单当作流失处理。",
            },
        ],
        "watch_items": ca_watch_items[:3],
        "recommended_questions": [
            "哪些客户值得我优先跟进？",
            "备注里最常见的客户顾虑是什么？",
            "怎么把已接通线索推进到到店？",
        ],
    }

    return {
        "default_role": "GM",
        "roles": {
            "GM": gm,
            "SM": sm,
            "CA": ca,
        },
    }


def build_action_cards(
    *,
    df: pd.DataFrame,
    metrics: dict[str, Any],
    overall_metrics: dict[str, Any],
    funnel: dict[str, Any],
    attribution: dict[str, Any],
    qualitative: dict[str, Any],
) -> list[dict[str, Any]]:
    if metrics["net_valid_leads"] == 0:
        return []

    cards: list[dict[str, Any]] = []
    net_valid = metrics["net_valid_leads"]
    weakest_store = attribution["dimensions"]["store"]["weakest_segment"]

    connect_target = round(
        min(max(max(metrics["connect_24h_rate"] + 0.08, overall_metrics["connect_24h_rate"]), 0.78), 0.92),
        4,
    )
    extra_connected = max(
        int(round(net_valid * max(connect_target - metrics["connect_24h_rate"], 0))),
        1,
    )
    cards.append(
        {
            "id": "response-recovery",
            "priority": "P1" if metrics["overdue_48h_ratio"] > 0.25 else "P2",
            "title": (
                "先清理沉默线索，把首呼时效拉回经营基线"
                if metrics["connect_24h_rate"] < 0.8 or metrics["overdue_48h_ratio"] > 0.25
                else "保持首呼节奏，继续放大高意向线索优先级"
            ),
            "owner_role": "SM",
            "owner_label": ROLE_LABELS["SM"],
            "target_metric": "24H接通率",
            "current_value": metrics["connect_24h_rate"],
            "target_value": connect_target,
            "unit": "rate",
            "expected_uplift": f"预计多带来 {extra_connected} 条及时接通线索，并压降超48H未跟进占比。",
            "reason": (
                f"当前24H接通率为 {format_pct(metrics['connect_24h_rate'])}，"
                f"超48H未跟进占比 {format_pct(metrics['overdue_48h_ratio'])}。"
            ),
            "next_step": "按门店拉出24小时未接通和48小时未跟进清单，由销售经理按天清零。",
        }
    )

    bottleneck = funnel["bottleneck"]
    if bottleneck["to_stage"] == "72H加微":
        target_metric = "72H加微率"
        current_value = metrics["wechat_conversion_72h"]
        target_value = round(min(max(current_value + 0.08, 0.55), 0.85), 4)
        uplift_count = max(int(round(net_valid * max(target_value - current_value, 0))), 1)
        cards.append(
            {
                "id": "wechat-recovery",
                "priority": "P1",
                "title": "把首通后的加微承接补起来",
                "owner_role": "CA",
                "owner_label": ROLE_LABELS["CA"],
                "target_metric": target_metric,
                "current_value": current_value,
                "target_value": target_value,
                "unit": "rate",
                "expected_uplift": f"预计多沉淀 {uplift_count} 条私域线索，后续邀约到店更稳定。",
                "reason": bottleneck["message"],
                "next_step": "要求首通后30分钟内发起加微，并统一加微话术与二次触达节奏。",
            }
        )
    elif bottleneck["to_stage"] == "首次到店":
        current_value = metrics["visit_rate"]
        target_value = round(min(max(current_value + 0.06, 0.35), 0.65), 4)
        uplift_count = max(int(round(net_valid * max(target_value - current_value, 0))), 1)
        cards.append(
            {
                "id": "visit-recovery",
                "priority": "P1",
                "title": "把邀约到店做成团队本周的第一经营动作",
                "owner_role": "SM",
                "owner_label": ROLE_LABELS["SM"],
                "target_metric": "到店率",
                "current_value": current_value,
                "target_value": target_value,
                "unit": "rate",
                "expected_uplift": f"预计多带来 {uplift_count} 条到店线索，为后续成交补充弹药。",
                "reason": bottleneck["message"],
                "next_step": "把已接通未到店客户单独建池，按门店复盘邀约话术、试驾资源和到店激励。",
            }
        )
    else:
        current_value = metrics["deal_rate"]
        target_value = round(min(max(current_value + 0.03, 0.15), 0.35), 4)
        uplift_count = max(int(round(net_valid * max(target_value - current_value, 0))), 1)
        cards.append(
            {
                "id": "deal-recovery",
                "priority": "P1" if bottleneck["to_stage"] == "成交" else "P2",
                "title": "围绕临门一脚阶段做成交转化专项复盘",
                "owner_role": "GM" if bottleneck["to_stage"] == "成交" else "SM",
                "owner_label": ROLE_LABELS["GM"] if bottleneck["to_stage"] == "成交" else ROLE_LABELS["SM"],
                "target_metric": "成交率",
                "current_value": current_value,
                "target_value": target_value,
                "unit": "rate",
                "expected_uplift": f"预计多转化 {uplift_count} 条成交线索，把结果层拉回到更稳的水平。",
                "reason": bottleneck["message"],
                "next_step": "抽检到店后未成交客户，复盘试驾、价格、竞品和审批环节是否存在明显断点。",
            }
        )

    top_loss_reason = metrics["top_loss_reasons"][0]["reason"] if metrics["top_loss_reasons"] else ""
    top_signal = qualitative["note_signals"][0]["label"] if qualitative["note_signals"] else ""
    if qualitative["non_deal_revenue_lead_count"] > 0:
        current_value = qualitative["non_deal_revenue_lead_count"]
        target_value = current_value + max(int(round(current_value * 0.5)), 2)
        cards.append(
            {
                "id": "revenue-salvage",
                "priority": "P2",
                "title": "把未成交但有收入的线索纳入二次经营机会池",
                "owner_role": "CA",
                "owner_label": ROLE_LABELS["CA"],
                "target_metric": "可继续经营机会数",
                "current_value": current_value,
                "target_value": target_value,
                "unit": "count",
                "expected_uplift": f"预计本周至少再激活 {target_value - current_value} 条可经营线索，避免低估客户价值。",
                "reason": qualitative["summary"],
                "next_step": "把这批线索单独建池，按保险、精品、延保、售后机会做二次跟进，不再只盯整车成交。",
            }
        )
    else:
        current_value = metrics["deal_rate"]
        target_value = round(min(max(current_value + 0.03, 0.16), 0.35), 4)
        uplift_count = max(int(round(net_valid * max(target_value - current_value, 0))), 1)
        cards.append(
            {
                "id": "loss-review",
                "priority": "P2",
                "title": f"围绕“{top_loss_reason or top_signal or '主要流失信号'}”做专项复盘",
                "owner_role": "GM" if top_loss_reason in {"价格", "竞品"} else "SM",
                "owner_label": ROLE_LABELS["GM"] if top_loss_reason in {"价格", "竞品"} else ROLE_LABELS["SM"],
                "target_metric": "成交率",
                "current_value": current_value,
                "target_value": target_value,
                "unit": "rate",
                "expected_uplift": f"预计多追回 {uplift_count} 条成交机会，并减少同类原因重复流失。",
                "reason": (
                    f"当前主要流失原因集中在“{top_loss_reason}”。"
                    if top_loss_reason
                    else f"备注里最常见的客户顾虑是“{top_signal}”。"
                ),
                "next_step": "把同类战败线索集中复盘，补价格策略、竞品对比和异议处理话术。",
            }
        )

    if len(cards) < 3:
        current_value = metrics["deal_rate"]
        target_value = round(min(current_value + 0.02, 0.35), 4)
        uplift_count = max(int(round(net_valid * max(target_value - current_value, 0))), 1)
        cards.append(
            {
                "id": "playbook-copy",
                "priority": "P3",
                "title": "复制高转化对象打法，避免问题只靠个别强人撑住",
                "owner_role": "SM",
                "owner_label": ROLE_LABELS["SM"],
                "target_metric": "成交率",
                "current_value": current_value,
                "target_value": target_value,
                "unit": "rate",
                "expected_uplift": f"预计带来 {uplift_count} 条额外成交机会，让优秀打法可复制。",
                "reason": (
                    f"当前可重点对标{weakest_store['segment']}之外的高转化门店打法。"
                    if weakest_store
                    else "当前更适合把优秀顾问和门店打法沉淀成标准动作。"
                ),
                "next_step": "挑一家具备代表性的高转化门店做动作拆解，再同步到同类门店执行。",
            }
        )

    priority_order = {"P1": 0, "P2": 1, "P3": 2}
    cards.sort(key=lambda item: priority_order[item["priority"]])
    return cards[:3]


def build_weekly_focus(action_cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    due_windows = ["48小时内", "本周三前", "本周复盘会前"]
    rows: list[dict[str, Any]] = []
    for index, card in enumerate(action_cards[:3]):
        rows.append(
            {
                "title": card["title"],
                "owner_role": card["owner_role"],
                "owner_label": card["owner_label"],
                "reason": card["reason"],
                "action": card["next_step"],
                "due_window": due_windows[index],
                "expected_result": card["expected_uplift"],
            }
        )
    return rows


def build_signal_metrics(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key in [
        "connect_24h_rate",
        "visit_rate",
        "deal_rate",
        "wechat_conversion_72h",
        "overdue_48h_ratio",
    ]:
        spec = KPI_TARGETS[key]
        current = float(metrics.get(key, 0.0))
        target = float(spec["target"])
        direction = str(spec["direction"])
        delta = current - target if direction == "higher" else target - current

        if delta >= 0:
            status = "good"
            gap_text = "已达标"
        elif delta >= -0.05:
            status = "watch"
            gap_text = f"距目标 {format_pct_points(delta)}"
        else:
            status = "risk"
            gap_text = f"落后目标 {format_pct_points(delta)}"

        if direction == "lower" and current <= target:
            status = "good"
            gap_text = "已进入安全区"
        elif direction == "lower" and current <= target + 0.05:
            status = "watch"
            gap_text = f"高于安全线 {format_pct_points(current - target)}"
        elif direction == "lower":
            status = "risk"
            gap_text = f"高于安全线 {format_pct_points(current - target)}"

        summary = (
            f"{spec['label']}当前为 {format_metric_value(current, 'rate')}，"
            f"目标值 {format_metric_value(target, 'rate')}。"
        )
        if key == "overdue_48h_ratio":
            summary = (
                f"{spec['label']}当前为 {format_metric_value(current, 'rate')}，"
                f"建议控制在 {format_metric_value(target, 'rate')} 以内。"
            )

        rows.append(
            {
                "key": key,
                "label": spec["label"],
                "current_value": current,
                "target_value": target,
                "unit": "rate",
                "status": status,
                "gap_text": gap_text,
                "summary": summary,
            }
        )
    return rows


def build_opportunity_pool(
    df: pd.DataFrame, qualitative: dict[str, Any]
) -> list[dict[str, Any]]:
    if df.empty:
        return []

    stages = derive_stage_frames(df)
    net_valid = stages["net_valid"]
    active_pool = net_valid[net_valid["deal_at"].isna() & net_valid["lost_at"].isna()].copy()
    high_intent_open = active_pool[active_pool["lead_level"].isin(HIGH_VALUE_LEVELS)]
    connected_ids = set(stages["connected_24h"]["lead_id"].tolist())
    connected_not_visit = active_pool[
        active_pool["lead_id"].isin(connected_ids) & active_pool["first_visit_at"].isna()
    ]
    visited_not_deal = net_valid[
        net_valid["first_visit_at"].notna()
        & net_valid["deal_at"].isna()
        & net_valid["lost_at"].isna()
    ]
    stale_pool = active_pool[
        active_pool["last_follow_up_at"].isna()
        | (
            active_pool["last_follow_up_at"].notna()
            & (
                (pd.Timestamp("2026-06-30") - active_pool["last_follow_up_at"]).dt.total_seconds()
                > 48 * 3600
            )
        )
    ]

    rows = [
        {
            "key": "high_intent_open",
            "label": "高意向未成交",
            "count": int(len(high_intent_open)),
            "priority": "P1",
            "summary": "这批线索最接近结果层，是最值得老板优先关注的机会池。",
            "next_step": "先看这些线索卡在价格、竞品还是跟进时效，再决定是促单还是策略支持。",
        },
        {
            "key": "connected_not_visit",
            "label": "已接通未到店",
            "count": int(len(connected_not_visit)),
            "priority": "P1",
            "summary": "说明首呼已经完成，但邀约和到店承接还没真正转起来。",
            "next_step": "优先排查邀约话术、试驾资源和门店到店激励，避免线索停在半路。",
        },
        {
            "key": "stale_pool",
            "label": "超时未跟进",
            "count": int(len(stale_pool)),
            "priority": "P2",
            "summary": "这是最容易被浪费掉的机会池，通常能快速拉出一批可恢复线索。",
            "next_step": "按区域或门店先看沉默线索规模，再决定优先清理哪一批。",
        },
        {
            "key": "non_deal_value",
            "label": "未成交但仍有经营价值",
            "count": int(qualitative["non_deal_revenue_lead_count"]),
            "priority": "P2",
            "summary": "不能只按整车成交判断价值，这批线索仍可能贡献保险、精品或售后收入。",
            "next_step": "把这批线索单独看作二次经营机会，而不是简单判为失败。",
        },
        {
            "key": "visit_not_deal",
            "label": "已到店待转化",
            "count": int(len(visited_not_deal)),
            "priority": "P3",
            "summary": "已经完成到店，离结果更近，适合重点看最后一公里的转化问题。",
            "next_step": "继续复盘试驾、价格、竞品和审批环节，判断是否需要高层支持。",
        },
    ]
    rows.sort(key=lambda item: (item["priority"], -item["count"]))
    return rows[:4]


def build_executive_brief(
    *,
    signals: list[dict[str, Any]],
    opportunities: list[dict[str, Any]],
    action_cards: list[dict[str, Any]],
    attribution: dict[str, Any],
    qualitative: dict[str, Any],
) -> dict[str, Any]:
    top_risk = next((item for item in signals if item["status"] == "risk"), None)
    top_watch = next((item for item in signals if item["status"] == "watch"), None)
    top_signal = top_risk or top_watch or (signals[0] if signals else None)
    top_opportunity = max(opportunities, key=lambda item: item["count"], default=None)
    top_issue = attribution["top_issues"][0] if attribution["top_issues"] else None
    next_step = action_cards[0]["next_step"] if action_cards else "继续保持当前节奏。"

    headline = (
        f"老板当前最该先抓的是{top_signal['label']}。"
        if top_signal
        else "当前经营指标整体平稳。"
    )
    summary_parts: list[str] = []
    if top_signal:
        summary_parts.append(top_signal["summary"])
    if top_issue:
        summary_parts.append(
            f"当前主要拖累来自{top_issue['dimension_label']}{top_issue['segment']}。"
        )
    if qualitative["non_deal_revenue_lead_count"] > 0:
        summary_parts.append(
            f"同时有 {qualitative['non_deal_revenue_lead_count']} 条线索虽然未成交整车，但仍有补充收入价值。"
        )

    return {
        "headline": headline,
        "summary": " ".join(summary_parts) or "当前数据量较少，建议先看整体概览。",
        "top_risk": (
            f"{top_signal['label']}：{top_signal['gap_text']}" if top_signal else "暂无明显风险"
        ),
        "top_opportunity": (
            f"{top_opportunity['label']} {top_opportunity['count']} 条"
            if top_opportunity
            else "暂无明显机会池"
        ),
        "next_step": next_step,
    }


def infer_filters_from_question(df: pd.DataFrame, question: str) -> dict[str, str]:
    filters: dict[str, str] = {}
    for field in ("region", "channel", "store", "owner_role"):
        for value in sorted(df[field].dropna().astype(str).unique().tolist(), key=len, reverse=True):
            if value and value in question:
                filters[field] = value
                break
    return filters


def should_inherit_history(question: str) -> bool:
    return any(keyword in question for keyword in FOLLOW_UP_KEYWORDS)


def infer_filters_from_history(
    df: pd.DataFrame, history: list[dict[str, Any]] | None
) -> dict[str, str]:
    inherited: dict[str, str] = {}
    if not history:
        return inherited

    for item in reversed(history):
        if item.get("role") != "user":
            continue
        content = str(item.get("content", ""))
        filters = infer_filters_from_question(df, content)
        for key, value in filters.items():
            inherited.setdefault(key, value)
        if len(inherited) == 4:
            break
    return inherited


def finalize_chat_response(
    response: dict[str, Any],
    *,
    question: str,
    history: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    llm_answer, llm_error = maybe_generate_llm_answer(
        question=question,
        history=history or [],
        overview=response["overview"],
        rule_answer=response["answer"],
    )
    status = get_llm_status()
    response["mode"] = "rule"
    response["llm_enabled"] = status["enabled"]
    response["llm_provider"] = status["provider"]
    response["llm_model"] = status["model"]
    response["llm_error"] = llm_error
    if llm_answer:
        response["answer"] = llm_answer
        response["mode"] = "llm"
    return response


def answer_question(
    question: str,
    filters: dict[str, str] | None = None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    dataset = load_active_dataset()
    detected_filters = infer_filters_from_question(dataset, question)
    history_filters = (
        infer_filters_from_history(dataset, history)
        if should_inherit_history(question)
        else {}
    )
    merged_filters = {**history_filters, **detected_filters, **(filters or {})}
    context = create_context(merged_filters)
    overview = compute_overview(context)
    metrics = overview["metrics"]
    diagnosis = overview["diagnosis"]
    period_comparison = overview["period_comparison"]
    funnel = overview["funnel"]
    attribution = overview["attribution"]
    qualitative = overview["qualitative"]
    role_views = overview["role_views"]
    action_cards = overview["action_cards"]
    weekly_focus = overview["weekly_focus"]
    signals = overview["signals"]
    opportunities = overview["opportunities"]
    executive_brief = overview["executive_brief"]

    lower_question = question.lower()
    if any(keyword in question for keyword in ["一句话", "老板下一步", "下一步怎么做", "先看什么"]):
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "executive_brief",
            "answer": "\n".join(
                [
                    "结论：" + executive_brief["headline"],
                    "证据：" + executive_brief["summary"],
                    "机会：" + executive_brief["top_opportunity"],
                    "建议：" + executive_brief["next_step"],
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["达标", "信号灯", "风险指标", "哪些指标有问题", "没达标"]):
        risk_signals = [item for item in signals if item["status"] != "good"][:3]
        signal_lines = [
            f"{item['label']}：当前 {format_metric_value(item['current_value'], item['unit'])}，{item['gap_text']}"
            for item in (risk_signals or signals[:3])
        ]
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "signals",
            "answer": "\n".join(
                [
                    "当前经营信号：",
                    *signal_lines,
                    "建议优先处理最先进入风险区的指标，再看机会池里对应的线索对象。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["机会池", "值得跟进", "优先跟进", "哪些机会", "重点机会"]):
        lines = [
            f"{index + 1}. {item['label']} {item['count']} 条：{item['summary']}"
            for index, item in enumerate(opportunities[:4])
        ]
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "opportunities",
            "answer": "\n".join(
                [
                    "当前最值得优先关注的机会池：",
                    *lines,
                    "建议从数量最大且最接近成交的一类机会先切入。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["本周", "关注清单", "优先清单", "本周先抓"]):
        focus_lines = [
            f"{index + 1}. {item['title']}（{item['owner_label']}，{item['due_window']}）"
            for index, item in enumerate(weekly_focus[:3])
        ]
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "weekly_focus",
            "answer": "\n".join(
                [
                    "本周经营关注清单：",
                    *focus_lines,
                    "建议先按这三件事推进，再回头复盘指标有没有被真正拉动。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["GM", "SM", "CA", "老板看什么", "经理看什么", "顾问看什么", "角色视角"]):
        requested_role = "GM"
        if "SM" in question or "经理" in question:
            requested_role = "SM"
        if "CA" in question or "顾问" in question:
            requested_role = "CA"
        role_view = role_views["roles"][requested_role]
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "role_view",
            "answer": "\n".join(
                [
                    f"结论：{role_view['audience_label']}当前最该关注的是：{role_view['key_message']}",
                    "证据：" + "；".join(
                        [
                            f"{item['label']} {format_metric_value(item['value'], item['unit'])}"
                            for item in role_view["focus_metrics"]
                        ]
                    ),
                    "原因：" + "；".join(role_view["watch_items"][:2]),
                    "建议：可以继续追问“本周先抓什么”或“谁在拖后腿”。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(
        keyword in question
        for keyword in ["备注", "其他收入", "附加收入", "非整车收入", "精品收入", "保险收入"]
    ):
        revenue_types = "、".join(
            item["supplemental_revenue_type"] for item in qualitative["top_revenue_types"]
        )
        revenue_text = (
            f"当前识别到 {qualitative['supplemental_revenue_lead_count']} 条线索产生其他收入，"
            f"合计 {qualitative['supplemental_revenue_total']:.0f} 元。"
        )
        if qualitative["non_deal_revenue_lead_count"] > 0:
            revenue_text += (
                f" 其中 {qualitative['non_deal_revenue_lead_count']} 条线索虽然未成交整车，"
                "但已经产生附加收入。"
            )
        signal_text = (
            f"备注里最常见的信号是{qualitative['note_signals'][0]['label']}。"
            if qualitative["note_signals"]
            else "当前备注字段较少，没有形成明显的文本信号。"
        )
        type_text = f" 主要收入类型包括：{revenue_types}。" if revenue_types else ""
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "qualitative",
            "answer": "\n".join(
                [
                    "结论：" + qualitative["summary"],
                    "证据：" + revenue_text + type_text,
                    "原因：" + signal_text,
                    "建议：把这些备注和附加收入一起纳入经营判断，避免只按整车成交做单一结论。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(
        keyword in question
        for keyword in ["拖后腿", "贡献", "主要来自", "问题最大", "谁在拉低", "归因"]
    ):
        requested_dimension = infer_requested_dimension(question)
        if requested_dimension:
            dimension_payload = attribution["dimensions"][requested_dimension]
            weakest = dimension_payload["weakest_segment"]
            if weakest is None:
                text = f"当前没有足够数据分析{dimension_payload['label']}归因。"
            elif weakest["contribution_score"] > 0:
                text = "\n".join(
                    [
                        f"结论：当前{dimension_payload['label']}里拖累最大的是{weakest['segment']}。",
                        f"证据：净有效线索 {weakest['net_valid_leads']} 条，成交率 {format_pct(weakest['deal_rate'])}，较当前基线低 {format_pct_points(-weakest['deal_rate_gap'])}。",
                        f"原因：主要短板是{weakest['primary_issue']}。",
                        "建议：优先针对该维度下的问题对象做专项复盘，再继续下钻到门店和人员。",
                    ]
                )
            else:
                text = f"当前{dimension_payload['label']}各对象表现接近基线，没有明显单一拖累项。"
        else:
            top_issue = attribution["top_issues"][0] if attribution["top_issues"] else None
            if top_issue:
                text = "\n".join(
                    [
                        f"结论：当前主要拖累来自{top_issue['dimension_label']}{top_issue['segment']}。",
                        f"证据：问题贡献度 {top_issue['contribution_score']:.2f}，是当前最明显的下滑来源。",
                        f"原因：{top_issue['summary']}",
                        "建议：先围绕这个对象排查接通、加微、到店和成交链路，再判断是否需要扩大到同类对象。",
                    ]
                )
            else:
                text = "当前各维度表现比较接近，没有明显的单一拖累来源。"
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "attribution",
            "answer": text,
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["漏斗", "卡点", "哪一段", "转化链路"]):
        bottleneck = funnel["bottleneck"]
        stage_summary = " -> ".join(
            [
                f"{stage['label']} {stage['count']}"
                for stage in funnel["stages"]
            ]
        )
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "funnel",
            "answer": "\n".join(
                [
                    "结论：" + bottleneck["message"],
                    "证据：" + stage_summary,
                    "原因："
                    + f"{bottleneck['from_stage']}到{bottleneck['to_stage']}流失 {bottleneck['lost_count']} 条，"
                    + f"阶段转化率仅 {format_pct(1 - bottleneck['drop_rate'])}。",
                    "建议：先围绕这段链路排查跟进时效、加微承接和邀约动作，再看门店与渠道差异。",
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["趋势", "环比", "上周", "上期", "最近", "近7天"]):
        deltas = period_comparison["deltas"]
        text = (
            f"最近 {period_comparison['window_days']} 天（{period_comparison['current_label']}）"
            f"成交率为 {format_pct(period_comparison['current_metrics']['deal_rate'])}，"
            f"较上一周期变化 {format_pct_delta(deltas['deal_rate'])}；"
            f"到店率为 {format_pct(period_comparison['current_metrics']['visit_rate'])}，"
            f"变化 {format_pct_delta(deltas['visit_rate'])}；"
            f"24H接通率为 {format_pct(period_comparison['current_metrics']['connect_24h_rate'])}，"
            f"变化 {format_pct_delta(deltas['connect_24h_rate'])}。"
        )
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "trend",
            "answer": text,
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["为什么", "原因", "下滑", "下降"]):
        summary = (
            f"当前筛选范围内的成交率为 {format_pct(metrics['deal_rate'])}，"
            f"到店率为 {format_pct(metrics['visit_rate'])}，24H接通率为 {format_pct(metrics['connect_24h_rate'])}。"
        )
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "diagnosis",
            "answer": "\n".join(
                [
                    "结论：" + diagnosis["findings"][0],
                    "证据：" + summary,
                    "原因：" + "；".join(diagnosis["findings"]),
                    "建议：" + "；".join(diagnosis["actions"][:2]),
                ]
            ),
            "overview": overview,
        }, question=question, history=history)

    if any(keyword in question for keyword in ["排名", "最好", "最差", "top", "TOP"]) or "哪个" in question:
        dimension = "channel" if "渠道" in question else "store" if "门店" in question else "region"
        rows = overview["breakdowns"][dimension]
        if not rows:
            text = "当前没有可用于排名的数据。"
        else:
            best = rows[0]
            worst = rows[-1]
            text = (
                f"{dimension_label(dimension)}表现最好的是{best['dimension']}，成交率 {format_pct(best['deal_rate'])}；"
                f"当前列表中相对偏弱的是{worst['dimension']}，成交率 {format_pct(worst['deal_rate'])}。"
            )
        return finalize_chat_response(
            {"filters": merged_filters, "intent": "ranking", "answer": text, "overview": overview},
            question=question,
            history=history,
        )

    if any(keyword in question for keyword in ["提升", "改善", "怎么办", "建议", "抓什么"]):
        if action_cards:
            top_card = action_cards[0]
            summary = "；".join(
                [
                    f"{card['title']}（{card['owner_label']}，目标拉动{card['target_metric']}）"
                    for card in action_cards[:3]
                ]
            )
            answer = "\n".join(
                [
                    f"结论：当前最优先的动作是“{top_card['title']}”。",
                    "证据：" + summary,
                    "原因：" + top_card["reason"],
                    "建议：" + top_card["next_step"],
                ]
            )
        else:
            answer = "优先动作：" + "；".join(diagnosis["actions"][:3])
        return finalize_chat_response({
            "filters": merged_filters,
            "intent": "actions",
            "answer": answer,
            "overview": overview,
        }, question=question, history=history)

    if "概览" in question or "整体" in question or "总览" in question or "overview" in lower_question:
        text = (
            f"当前共有 {metrics['net_valid_leads']} 条净有效线索，成交 {metrics['deal_count']} 条，"
            f"成交率 {format_pct(metrics['deal_rate'])}，到店率 {format_pct(metrics['visit_rate'])}，"
            f"24H接通率 {format_pct(metrics['connect_24h_rate'])}。"
        )
        return finalize_chat_response(
            {"filters": merged_filters, "intent": "overview", "answer": text, "overview": overview},
            question=question,
            history=history,
        )

    return finalize_chat_response({
        "filters": merged_filters,
        "intent": "overview",
        "answer": (
            "我已按老板常用视角先做了一次概览："
            f"净有效线索 {metrics['net_valid_leads']} 条，成交率 {format_pct(metrics['deal_rate'])}，"
            f"到店率 {format_pct(metrics['visit_rate'])}。如需继续追问，可以直接问“为什么华东成交下滑”或“哪个渠道最好”。"
        ),
        "overview": overview,
    }, question=question, history=history)


def format_pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def format_pct_delta(value: float) -> str:
    prefix = "+" if value > 0 else ""
    return f"{prefix}{value * 100:.1f}pct"


def format_pct_points(value: float) -> str:
    return f"{abs(value) * 100:.1f}pct"


def format_metric_value(value: float, unit: str) -> str:
    if unit == "rate":
        return format_pct(value)
    if unit == "currency":
        return f"{value:.0f}元"
    return str(int(round(value)))


def infer_requested_dimension(question: str) -> str | None:
    if "渠道" in question:
        return "channel"
    if "门店" in question:
        return "store"
    if any(keyword in question for keyword in ["岗位", "角色", "GM", "SM", "CA"]):
        return "owner_role"
    if any(keyword in question for keyword in ["区域", "大区"]):
        return "region"
    return None


def dimension_label(value: str) -> str:
    mapping = {
        "region": "区域",
        "channel": "渠道",
        "store": "门店",
        "owner_role": "岗位",
    }
    return mapping.get(value, value)
