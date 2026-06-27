from __future__ import annotations

import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .analytics import (
    answer_question,
    build_upload_artifacts,
    compute_overview,
    create_context,
    list_field_specs,
    read_uploaded_dataframe,
    persist_dataset,
)
from .llm import get_llm_status


class ChatHistoryItem(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1)
    intent: str | None = None


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2)
    filters: dict[str, str] = Field(default_factory=dict)
    history: list[ChatHistoryItem] = Field(default_factory=list)


app = FastAPI(
    title="Auto Sales Agent API",
    description="Analysis backend for automotive sales funnel insights.",
    version="0.1.0",
)


def parse_cors_origins() -> list[str]:
    raw_value = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()
    if not raw_value:
        return ["http://localhost:3000", "http://127.0.0.1:3000"]
    return [item.strip() for item in raw_value.split(",") if item.strip()]


cors_origins = parse_cors_origins()
allow_all_origins = "*" in cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all_origins else cors_origins,
    allow_credentials=not allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/analysis/llm-status")
def llm_status() -> dict[str, object]:
    return get_llm_status()


@app.get("/analysis/template")
def template() -> dict[str, object]:
    return {
        "fields": list_field_specs(),
        "required_columns": [
            item["field"] for item in list_field_specs() if item["required"]
        ],
        "notes": [
            "建议上传单表 Excel，系统会先尝试自动识别字段映射。",
            "第一版默认一行代表一条线索，时间字段支持 Excel 日期或标准日期时间格式。",
            "如果缺少必填字段，系统会先返回校验结果，不会直接进入分析。",
        ],
    }


@app.get("/analysis/overview")
def overview(
    region: str | None = Query(default=None),
    channel: str | None = Query(default=None),
    owner_role: str | None = Query(default=None),
    store: str | None = Query(default=None),
) -> dict[str, object]:
    filters = {
        key: value
        for key, value in {
            "region": region,
            "channel": channel,
            "owner_role": owner_role,
            "store": store,
        }.items()
        if value
    }
    return compute_overview(create_context(filters))


@app.post("/analysis/chat")
def chat(payload: ChatRequest) -> dict[str, object]:
    history = [item.model_dump() for item in payload.history]
    return answer_question(payload.question, payload.filters, history)


@app.post("/analysis/upload")
async def upload_dataset(file: UploadFile = File(...)) -> dict[str, object]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="仅支持 Excel 文件。")

    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        shutil.copyfileobj(file.file, temp_file)
        temp_path = Path(temp_file.name)

    try:
        raw_df = read_uploaded_dataframe(temp_path)
        normalized_df, report = build_upload_artifacts(raw_df)
        analysis = None

        if report["can_import"]:
            persist_dataset(normalized_df)
            analysis = compute_overview(create_context({}))

        return {
            "message": (
                f"上传完成，共识别 {len(raw_df)} 条记录。"
                if report["can_import"]
                else "上传已解析，但仍需补齐关键字段后才能进入正式分析。"
            ),
            "report": report,
            "analysis": analysis,
        }
    finally:
        temp_path.unlink(missing_ok=True)
