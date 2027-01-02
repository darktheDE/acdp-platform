import type { components } from "@/types/api";

export type HealthResponse = components["schemas"]["HealthResponse"];
export type KpiOverviewDTO = components["schemas"]["KpiOverviewDTO"];
export type DomainMetricDTO = components["schemas"]["DomainMetricDTO"];
export type SeasonalityMetricDTO = components["schemas"]["SeasonalityMetricDTO"];
export type ModeTeamMetricDTO = components["schemas"]["ModeTeamMetricDTO"];
export type OrganizerMetricDTO = components["schemas"]["OrganizerMetricDTO"];
export type AnalyticsDashboardDTO = components["schemas"]["AnalyticsDashboardDTO"];
export type CompetitionSummaryDTO = components["schemas"]["CompetitionSummaryDTO"];
export type CompetitionDetailDTO = components["schemas"]["CompetitionDetailDTO"];
export type PaginatedCompetitionsDTO = components["schemas"]["PaginatedCompetitionsDTO"];
export type PrizeTierDTO = components["schemas"]["PrizeTierDTO"];
export type TimelineStageDTO = components["schemas"]["TimelineStageDTO"];
export type UserProfileDTO = components["schemas"]["UserProfileDTO"];
export type StudentProfileDTO = components["schemas"]["StudentProfileDTO"];
export type ProfileUpdateRequest = components["schemas"]["ProfileUpdateRequest"];
export type PublicStudentProfileDTO = components["schemas"]["PublicStudentProfileDTO"];
export type TokenResponse = components["schemas"]["TokenResponse"];
export type BookmarkDTO = components["schemas"]["BookmarkDTO"];
export type RagCitationDTO = components["schemas"]["RagCitationDTO"];
export type RagChatResponse = components["schemas"]["RagChatResponse"];
export type ChatSessionDTO = components["schemas"]["ChatSessionDTO"];
export type ChatMessageDTO = components["schemas"]["ChatMessageDTO"];
export type AdminUserDTO = components["schemas"]["AdminUserDTO"];
export type AdminUserUpdateRequest = components["schemas"]["AdminUserUpdateRequest"];
export type AdminUsersSummaryDTO = components["schemas"]["AdminUsersSummaryDTO"];
export type AdminTelemetryDTO = components["schemas"]["AdminTelemetryDTO"];
export type AdminCacheRefreshRequest = components["schemas"]["AdminCacheRefreshRequest"];
export type AdminCacheRefreshDTO = components["schemas"]["AdminCacheRefreshDTO"];
export type TeamMemberDTO = components["schemas"]["TeamMemberDTO"];
export type CompetitionTeamDTO = components["schemas"]["CompetitionTeamDTO"];
export type CompetitionTeamsResponse = components["schemas"]["CompetitionTeamsResponse"];
export type TeamCreateRequest = components["schemas"]["TeamCreateRequest"];
export type TeamUpdateRequest = components["schemas"]["TeamUpdateRequest"];
export type TeamJoinRequest = components["schemas"]["TeamJoinRequest"];
export type TeamMemberActionRequest = components["schemas"]["TeamMemberActionRequest"];
export type MyTeamSummaryDTO = components["schemas"]["MyTeamSummaryDTO"];
export type TeamSummaryResponse = components["schemas"]["TeamSummaryResponse"];

export function getApiBaseUrl(): string {
  if (typeof window === "undefined") {
    return process.env.INTERNAL_API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  }
  if (process.env.NEXT_PUBLIC_USE_REWRITE_PROXY === "true") {
    return "";
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null; next?: { revalidate?: number | false; tags?: string[] } } = {},
): Promise<T> {
  const { token, headers, next, ...rest } = options;
  const reqHeaders = new Headers(headers);
  if (!reqHeaders.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    reqHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    reqHeaders.set("Authorization", `Bearer ${token}`);
  }

  const fetchInit: RequestInit & { next?: { revalidate?: number | false; tags?: string[] } } = {
    ...rest,
    headers: reqHeaders,
    credentials: "include",
    cache: rest.cache ?? (next ? undefined : "no-store"),
  };
  if (next) {
    fetchInit.next = next;
  }

  const res = await fetch(`${getApiBaseUrl()}${path}`, fetchInit);

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = (await res.json()) as { detail?: unknown };
      if (typeof errJson?.detail === "string") {
        detail = errJson.detail;
      } else if (Array.isArray(errJson?.detail)) {
        detail = errJson.detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item
              ? String((item as { msg: unknown }).msg)
              : JSON.stringify(item),
          )
          .join("; ");
      } else if (errJson?.detail !== undefined && errJson?.detail !== null) {
        detail = JSON.stringify(errJson.detail);
      }
    } catch {
      // Ignore non-JSON error body
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function apiFetchBlob(
  path: string,
  options: { token?: string | null } = {},
): Promise<Blob> {
  const reqHeaders = new Headers();
  if (options.token) {
    reqHeaders.set("Authorization", `Bearer ${options.token}`);
  }
  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    headers: reqHeaders,
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(res.status, `HTTP ${res.status}`);
  }
  return res.blob();
}
