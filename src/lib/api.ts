import type {
  ChatResponse,
  ChatHistoryItem,
  LlmStatus,
  OverviewResponse,
  UploadResponse,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

type Filters = Record<string, string>;

function buildQuery(filters: Filters) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value) {
      params.set(key, value);
    }
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

async function handleJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.detail || payload?.message || "请求失败");
  }
  return response.json();
}

export async function fetchOverview(filters: Filters): Promise<OverviewResponse> {
  const response = await fetch(`${API_BASE}/analysis/overview${buildQuery(filters)}`, {
    cache: "no-store",
  });
  return handleJson<OverviewResponse>(response);
}

export async function uploadDataset(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE}/analysis/upload`, {
    method: "POST",
    body: formData,
  });

  return handleJson<UploadResponse>(response);
}

export async function sendQuestion(
  question: string,
  filters: Filters,
  history: ChatHistoryItem[],
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/analysis/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ question, filters, history }),
  });
  return handleJson<ChatResponse>(response);
}

export async function fetchLlmStatus(): Promise<LlmStatus> {
  const response = await fetch(`${API_BASE}/analysis/llm-status`, {
    cache: "no-store",
  });
  return handleJson<LlmStatus>(response);
}
