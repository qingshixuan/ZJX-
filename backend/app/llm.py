from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, request


DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
REQUEST_TIMEOUT_SECONDS = 30


def get_llm_status() -> dict[str, Any]:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    base_url = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL).strip()
    provider = os.getenv("LLM_PROVIDER_NAME", "OpenAI-compatible").strip()

    enabled = bool(api_key and model)
    return {
        "enabled": enabled,
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "mode_label": "真实大模型" if enabled else "规则分析模式",
    }


def maybe_generate_llm_answer(
    *,
    question: str,
    history: list[dict[str, Any]],
    overview: dict[str, Any],
    rule_answer: str,
) -> tuple[str | None, str | None]:
    status = get_llm_status()
    if not status["enabled"]:
        return None, None

    payload = {
        "model": status["model"],
        "temperature": 0.2,
        "messages": build_messages(
            question=question,
            history=history,
            overview=overview,
            rule_answer=rule_answer,
        ),
    }

    req = request.Request(
        url=f"{status['base_url']}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('LLM_API_KEY', '').strip()}",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read().decode("utf-8"))
            content = (
                body.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
            return (content or None), None
    except error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8")
        except Exception:
            detail = str(exc)
        return None, f"HTTP {exc.code}: {detail}"
    except Exception as exc:  # pragma: no cover - best effort fallback
        return None, str(exc)


def build_messages(
    *,
    question: str,
    history: list[dict[str, Any]],
    overview: dict[str, Any],
    rule_answer: str,
) -> list[dict[str, str]]:
    recent_history = [
        {
            "role": item.get("role", "user"),
            "content": item.get("content", ""),
        }
        for item in history[-6:]
        if item.get("content")
    ]

    prompt_payload = {
        "user_question": question,
        "analysis_snapshot": build_llm_snapshot(overview),
        "rule_answer": rule_answer,
    }

    return [
        {
            "role": "system",
            "content": (
                "你是汽车销售经营分析助手。"
                "必须严格基于提供的分析结果回答，不允许编造新数据或新指标。"
                "回答默认使用中文，适合老板阅读。"
                "优先使用“结论 / 证据 / 原因 / 建议”的结构。"
                "如果用户是追问，请结合历史问题继续上下文，不要把答案写成泛泛而谈。"
                "如果规则答案已经足够准确，可以在不改变含义的前提下润色表达。"
            ),
        },
        *recent_history,
        {
            "role": "user",
            "content": json.dumps(prompt_payload, ensure_ascii=False, indent=2),
        },
    ]


def build_llm_snapshot(overview: dict[str, Any]) -> dict[str, Any]:
    metrics = overview.get("metrics", {})
    trend = overview.get("trend", [])
    funnel = overview.get("funnel", {})
    attribution = overview.get("attribution", {})
    diagnosis = overview.get("diagnosis", {})
    qualitative = overview.get("qualitative", {})
    role_views = overview.get("role_views", {})
    action_cards = overview.get("action_cards", [])
    weekly_focus = overview.get("weekly_focus", [])
    signals = overview.get("signals", [])
    opportunities = overview.get("opportunities", [])
    executive_brief = overview.get("executive_brief", {})

    return {
        "filters": overview.get("filters", {}),
        "metrics": {
            "net_valid_leads": metrics.get("net_valid_leads"),
            "deal_rate": metrics.get("deal_rate"),
            "visit_rate": metrics.get("visit_rate"),
            "connect_24h_rate": metrics.get("connect_24h_rate"),
            "wechat_conversion_72h": metrics.get("wechat_conversion_72h"),
            "loss_rate": metrics.get("loss_rate"),
            "supplemental_revenue_total": metrics.get("supplemental_revenue_total"),
        },
        "trend": trend[-3:],
        "funnel_bottleneck": funnel.get("bottleneck"),
        "top_attribution_issues": attribution.get("top_issues", [])[:3],
        "diagnosis": diagnosis,
        "qualitative": qualitative,
        "role_views": role_views,
        "action_cards": action_cards[:3],
        "weekly_focus": weekly_focus[:3],
        "signals": signals[:5],
        "opportunities": opportunities[:4],
        "executive_brief": executive_brief,
    }
