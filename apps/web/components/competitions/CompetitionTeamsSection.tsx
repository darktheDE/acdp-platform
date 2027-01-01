"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Check,
  Crown,
  Edit3,
  ExternalLink,
  FileText,
  Lock,
  LogIn,
  Plus,
  Printer,
  Send,
  Trash2,
  Unlock,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import {
  apiFetch,
  apiFetchBlob,
  ApiError,
  type CompetitionTeamDTO,
  type CompetitionTeamsResponse,
  type TeamCreateRequest,
  type TeamMemberDTO,
  type TeamUpdateRequest,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

const ROLE_SUGGESTIONS = [
  "Team Leader",
  "Data Engineer",
  "AI / ML Engineer",
  "Backend Developer",
  "Frontend / UI-UX",
  "Business & Pitching",
];

type FilterTab = "all" | "recruiting" | "mine";

function getTeamStatusBadge(status: CompetitionTeamDTO["status"]): { label: string; className: string } {
  if (status === "recruiting") {
    return {
      label: "Đang tuyển thành viên",
      className: "bg-emerald-50 text-[var(--color-status-success)] dark:bg-emerald-950/40",
    };
  }
  if (status === "full") {
    return {
      label: "Đã đủ người",
      className: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300",
    };
  }
  return {
    label: "Đã đóng tuyển",
    className: "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]",
  };
}

function formatRuleSummary(data: CompetitionTeamsResponse): string {
  if (data.is_solo_only) {
    return "Thi cá nhân (1 người)";
  }
  if (data.gold_team_size_min !== null && data.gold_team_size_min !== undefined && data.gold_team_size_max !== null && data.gold_team_size_max !== undefined) {
    return data.gold_team_size_min === data.gold_team_size_max
      ? `Đúng ${data.gold_team_size_max} thành viên`
      : `${data.gold_team_size_min}–${data.gold_team_size_max} thành viên`;
  }
  if (data.gold_team_size_max !== null && data.gold_team_size_max !== undefined) {
    return `Tối đa ${data.gold_team_size_max} thành viên`;
  }
  return `Chưa công bố trần (mặc định tối đa ${data.effective_max_members} thành viên)`;
}

export function CompetitionTeamsSection({
  competitionKey,
  competitionName,
}: {
  competitionKey: string;
  competitionName: string;
}) {
  const { user, accessToken } = useAuth();
  const [data, setData] = useState<CompetitionTeamsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [filterTab, setFilterTab] = useState<FilterTab>("all");
  const [busyTeamId, setBusyTeamId] = useState<string | null>(null);

  // Create team form state
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [createSubmitting, setCreateSubmitting] = useState(false);
  const [teamName, setTeamName] = useState("");
  const [maxMembers, setMaxMembers] = useState(4);
  const [description, setDescription] = useState("");
  const [lookingRoles, setLookingRoles] = useState<string[]>([]);
  const [requiredSkills, setRequiredSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState("");
  const [contactNote, setContactNote] = useState("");

  // Join request inline form state (per team)
  const [joiningTeamId, setJoiningTeamId] = useState<string | null>(null);
  const [joinPosition, setJoinPosition] = useState("");
  const [joinMessage, setJoinMessage] = useState("");

  // Edit team inline state
  const [editingTeamId, setEditingTeamId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editMaxMembers, setEditMaxMembers] = useState(4);
  const [editDescription, setEditDescription] = useState("");
  const [editContactNote, setEditContactNote] = useState("");
  const [confirmDisbandId, setConfirmDisbandId] = useState<string | null>(null);

  const loadTeams = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await apiFetch<CompetitionTeamsResponse>(`/api/v1/competitions/${competitionKey}/teams`, {
        token: accessToken,
      });
      setData(res);
      setMaxMembers(
        res.gold_team_size_max && res.gold_team_size_max >= 2
          ? res.gold_team_size_max
          : Math.min(4, res.effective_max_members),
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể tải danh sách đội thi.");
    } finally {
      setLoading(false);
    }
  }, [competitionKey, accessToken]);

  useEffect(() => {
    void loadTeams();
  }, [loadTeams]);

  const allTeams = useMemo(() => data?.teams ?? [], [data]);

  const filteredTeams = useMemo(() => {
    return allTeams.filter((team) => {
      if (filterTab === "recruiting") {
        return team.status === "recruiting";
      }
      if (filterTab === "mine") {
        return (
          team.viewer_is_leader ||
          team.viewer_membership_status === "approved" ||
          team.viewer_membership_status === "pending"
        );
      }
      return true;
    });
  }, [allTeams, filterTab]);

  const toggleCreateRole = (roleLabel: string) => {
    setLookingRoles((prev) =>
      prev.includes(roleLabel) ? prev.filter((r) => r !== roleLabel) : prev.length < 10 ? [...prev, roleLabel] : prev,
    );
  };

  const addCreateSkill = (raw: string) => {
    const cleaned = raw.trim();
    if (!cleaned) return;
    if (requiredSkills.some((s) => s.toLowerCase() === cleaned.toLowerCase())) {
      setSkillInput("");
      return;
    }
    if (requiredSkills.length >= 15) return;
    setRequiredSkills((prev) => [...prev, cleaned]);
    setSkillInput("");
  };

  const handleCreateTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    setCreateSubmitting(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const payload: TeamCreateRequest = {
        name: teamName.trim(),
        description: description.trim() || null,
        looking_for_roles: lookingRoles,
        required_skills: requiredSkills,
        contact_note: contactNote.trim() || null,
        max_members: maxMembers,
      };
      await apiFetch<CompetitionTeamDTO>(`/api/v1/competitions/${competitionKey}/teams`, {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(payload),
      });
      setTeamName("");
      setDescription("");
      setLookingRoles([]);
      setRequiredSkills([]);
      setContactNote("");
      setShowCreateForm(false);
      setStatusMsg("Đã tạo đội thi mới thành công.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể tạo đội thi.");
    } finally {
      setCreateSubmitting(false);
    }
  };

  const handleSubmitJoin = async (teamId: string) => {
    if (!accessToken) return;
    setBusyTeamId(teamId);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch<CompetitionTeamDTO>(`/api/v1/teams/${teamId}/join`, {
        method: "POST",
        token: accessToken,
        body: JSON.stringify({
          desired_position: joinPosition.trim() || null,
          join_message: joinMessage.trim() || null,
        }),
      });
      setJoiningTeamId(null);
      setJoinPosition("");
      setJoinMessage("");
      setStatusMsg("Đã gửi yêu cầu tham gia đội. Đội trưởng sẽ xem Hồ sơ Mini-CV của bạn.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể gửi yêu cầu tham gia đội.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const handleLeaveOrWithdraw = async (teamId: string, isApproved: boolean) => {
    if (!accessToken) return;
    setBusyTeamId(teamId);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch<CompetitionTeamDTO>(`/api/v1/teams/${teamId}/leave`, {
        method: "POST",
        token: accessToken,
      });
      setStatusMsg(isApproved ? "Bạn đã rời khỏi đội." : "Đã rút yêu cầu tham gia đội.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể thực hiện thao tác.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const handleMemberAction = async (
    teamId: string,
    membershipId: string,
    action: "approve" | "reject" | "remove",
  ) => {
    if (!accessToken) return;
    setBusyTeamId(teamId);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch<CompetitionTeamDTO>(`/api/v1/teams/${teamId}/members/${membershipId}`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify({ action }),
      });
      const msgMap = {
        approve: "Đã duyệt thành viên vào đội.",
        reject: "Đã từ chối yêu cầu tham gia.",
        remove: "Đã mời thành viên rời khỏi đội.",
      };
      setStatusMsg(msgMap[action]);
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể cập nhật trạng thái thành viên.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const handleToggleClosed = async (team: CompetitionTeamDTO) => {
    if (!accessToken) return;
    setBusyTeamId(team.id);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const nextStatus: TeamUpdateRequest["status"] = team.status === "closed" ? "recruiting" : "closed";
      await apiFetch<CompetitionTeamDTO>(`/api/v1/teams/${team.id}`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify({ status: nextStatus }),
      });
      setStatusMsg(nextStatus === "closed" ? "Đã đóng nhận thành viên mới." : "Đã mở lại trạng thái tuyển thành viên.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể thay đổi trạng thái tuyển.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const startEditingTeam = (team: CompetitionTeamDTO) => {
    setEditingTeamId(team.id);
    setEditName(team.name);
    setEditMaxMembers(team.max_members);
    setEditDescription(team.description || "");
    setEditContactNote(team.contact_note || "");
  };

  const handleSaveEditTeam = async (teamId: string) => {
    if (!accessToken) return;
    setBusyTeamId(teamId);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch<CompetitionTeamDTO>(`/api/v1/teams/${teamId}`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify({
          name: editName.trim(),
          max_members: editMaxMembers,
          description: editDescription.trim() || null,
          contact_note: editContactNote.trim() || null,
        }),
      });
      setEditingTeamId(null);
      setStatusMsg("Đã cập nhật thông tin đội.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể cập nhật thông tin đội.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const handleDisbandTeam = async (teamId: string) => {
    if (!accessToken) return;
    setBusyTeamId(teamId);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch<void>(`/api/v1/teams/${teamId}`, {
        method: "DELETE",
        token: accessToken,
      });
      setConfirmDisbandId(null);
      setStatusMsg("Đã giải tán đội thi.");
      await loadTeams();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Không thể giải tán đội.");
    } finally {
      setBusyTeamId(null);
    }
  };

  const handleDownloadCv = async (member: TeamMemberDTO) => {
    if (!member.cv_download_path || !accessToken) return;
    try {
      const blob = await apiFetchBlob(member.cv_download_path, { token: accessToken });
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      setErrorMsg("Không thể mở tệp PDF CV của thành viên.");
    }
  };

  return (
    <section
      id="competition-teams"
      className="space-y-4 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-[var(--color-brand-primary)]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[var(--color-text-primary)]">
              Tìm &amp; Lập đội thi ({allTeams.length})
            </h2>
          </div>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            Quy định cuộc thi <span className="font-medium text-[var(--color-text-primary)]">{competitionName}</span>:{" "}
            <span className="font-mono font-semibold text-[var(--color-brand-primary)]">
              {data ? formatRuleSummary(data) : "Đang tải quy mô đội..."}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {user && (
            <Link
              href="/profile"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
            >
              <FileText className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Hồ sơ Mini-CV</span>
            </Link>
          )}
          {!user ? (
            <Link
              href="/login"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-3.5 py-1.5 text-xs font-semibold text-white dark:text-slate-950"
            >
              <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Đăng nhập để lập hoặc xin vào đội</span>
            </Link>
          ) : data && !data.is_solo_only && !data.viewer_active_team_id ? (
            <button
              type="button"
              onClick={() => setShowCreateForm((prev) => !prev)}
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-3.5 py-1.5 text-xs font-semibold text-white dark:text-slate-950"
            >
              {showCreateForm ? <X className="h-3.5 w-3.5" aria-hidden="true" /> : <Plus className="h-3.5 w-3.5" aria-hidden="true" />}
              <span>{showCreateForm ? "Đóng biểu mẫu" : "Tạo đội mới"}</span>
            </button>
          ) : null}
        </div>
      </div>

      {statusMsg && (
        <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-[var(--color-status-success)] dark:border-emerald-900/50 dark:bg-emerald-950/30">
          {statusMsg}
        </p>
      )}
      {errorMsg && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300">
          {errorMsg}
        </p>
      )}

      {data?.is_solo_only && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
          Cuộc thi này thi theo hình thức cá nhân (1 người), không hỗ trợ lập đội.
        </div>
      )}

      {data?.viewer_active_team_id && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs text-[var(--color-status-success)] dark:border-emerald-900/50 dark:bg-emerald-950/20">
          <div className="flex items-center gap-2">
            <UserCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Bạn đã là thành viên chính thức của một đội trong cuộc thi này.</span>
          </div>
          <Link
            href={`/teams/${data.viewer_active_team_id}`}
            className="inline-flex items-center gap-1 font-semibold underline hover:opacity-80"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Xem trang đội &amp; In</span>
          </Link>
        </div>
      )}

      {showCreateForm && data && !data.is_solo_only && (
        <form
          onSubmit={(e) => void handleCreateTeam(e)}
          className="space-y-4 rounded-xl border border-[var(--color-brand-primary)]/40 bg-[var(--color-canvas)] p-4"
        >
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">Khởi tạo đội thi mới</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label htmlFor="team-name-input" className="block text-xs font-medium text-[var(--color-text-primary)]">
                Tên đội <span className="text-rose-500">*</span>
              </label>
              <input
                id="team-name-input"
                type="text"
                required
                minLength={2}
                maxLength={120}
                value={teamName}
                onChange={(e) => setTeamName(e.target.value)}
                placeholder="Ví dụ: Data Hunters Team"
                className="mt-1 min-h-9 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)]"
              />
            </div>
            <div>
              <label htmlFor="team-max-members" className="block text-xs font-medium text-[var(--color-text-primary)]">
                Số thành viên tối đa (2–{data.effective_max_members})
              </label>
              <input
                id="team-max-members"
                type="number"
                min={2}
                max={data.effective_max_members}
                value={maxMembers}
                onChange={(e) => setMaxMembers(Number(e.target.value))}
                className="mt-1 min-h-9 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 font-mono text-sm text-[var(--color-text-primary)]"
              />
            </div>
          </div>

          <div>
            <span className="block text-xs font-medium text-[var(--color-text-primary)]">Vị trí đang tìm kiếm</span>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {ROLE_SUGGESTIONS.map((role) => {
                const selected = lookingRoles.includes(role);
                return (
                  <button
                    key={role}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => toggleCreateRole(role)}
                    className={`rounded-full border px-2.5 py-1 text-xs transition-colors ${
                      selected
                        ? "border-[var(--color-brand-primary)] bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
                        : "border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
                    }`}
                  >
                    {role}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label htmlFor="team-skill-input" className="block text-xs font-medium text-[var(--color-text-primary)]">
              Kỹ năng ưu tiên (tối đa 15 thẻ)
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="team-skill-input"
                type="text"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCreateSkill(skillInput);
                  }
                }}
                placeholder="Nhập kỹ năng rồi nhấn Thêm (ví dụ: Python, PyTorch, SQL)"
                className="min-h-9 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)]"
              />
              <button
                type="button"
                onClick={() => addCreateSkill(skillInput)}
                className="min-h-9 rounded-lg border border-[var(--color-border)] px-3 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
              >
                Thêm
              </button>
            </div>
            {requiredSkills.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {requiredSkills.map((sk) => (
                  <span
                    key={sk}
                    className="inline-flex items-center gap-1 rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-xs text-[var(--color-text-primary)]"
                  >
                    {sk}
                    <button
                      type="button"
                      onClick={() => setRequiredSkills((prev) => prev.filter((item) => item !== sk))}
                      aria-label={`Xóa kỹ năng ${sk}`}
                      className="text-[var(--color-text-muted)] hover:text-rose-500"
                    >
                      <X className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="team-desc-input" className="block text-xs font-medium text-[var(--color-text-primary)]">
                Mô tả định hướng &amp; mục tiêu đội
              </label>
              <textarea
                id="team-desc-input"
                rows={2}
                maxLength={1000}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Ví dụ: Mục tiêu vào Chung kết, họp online 2 buổi/tuần..."
                className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-2.5 text-sm text-[var(--color-text-primary)]"
              />
            </div>
            <div>
              <label htmlFor="team-contact-input" className="block text-xs font-medium text-[var(--color-text-primary)]">
                Liên hệ nội bộ (chỉ thành viên đã duyệt mới thấy)
              </label>
              <textarea
                id="team-contact-input"
                rows={2}
                maxLength={300}
                value={contactNote}
                onChange={(e) => setContactNote(e.target.value)}
                placeholder="Ví dụ: Link nhóm Zalo/Discord hoặc SĐT trưởng nhóm..."
                className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-2.5 text-sm text-[var(--color-text-primary)]"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              className="min-h-9 rounded-lg border border-[var(--color-border)] px-3 text-xs font-medium text-[var(--color-text-muted)]"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={createSubmitting}
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-4 text-xs font-semibold text-white disabled:opacity-60 dark:text-slate-950"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{createSubmitting ? "Đang tạo đội..." : "Xác nhận tạo đội"}</span>
            </button>
          </div>
        </form>
      )}

      {!loading && allTeams.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              { id: "all", label: `Tất cả (${allTeams.length})` },
              {
                id: "recruiting",
                label: `Đang tuyển (${allTeams.filter((t) => t.status === "recruiting").length})`,
              },
              ...(user ? [{ id: "mine" as const, label: "Liên quan đến tôi" }] : []),
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilterTab(tab.id)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                filterTab === tab.id
                  ? "border-[var(--color-brand-primary)] bg-[var(--color-brand-primary)]/10 text-[var(--color-brand-primary)]"
                  : "border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <p className="py-4 text-center text-xs text-[var(--color-text-muted)]">Đang tải danh sách đội thi...</p>
      ) : filteredTeams.length === 0 ? (
        <div className="rounded-lg border border-dashed border-[var(--color-border)] p-5 text-center text-xs text-[var(--color-text-muted)]">
          {data?.is_solo_only
            ? "Không có danh sách đội vì cuộc thi chỉ dành cho thí sinh cá nhân."
            : "Chưa có đội nào phù hợp bộ lọc. Bạn có thể tạo đội đầu tiên để kết nối đồng đội ngay trên cuộc thi này."}
        </div>
      ) : (
        <div className="space-y-4">
          {filteredTeams.map((team) => {
            const badge = getTeamStatusBadge(team.status);
            const pct = Math.min(100, Math.round((team.approved_count / team.max_members) * 100));
            const isBusy = busyTeamId === team.id;
            const teamLookingRoles = team.looking_for_roles ?? [];
            const teamRequiredSkills = team.required_skills ?? [];
            const teamMembers = team.members ?? [];
            const teamPending = team.pending_requests ?? [];
            const canApply =
              Boolean(user) &&
              !data?.viewer_active_team_id &&
              team.status === "recruiting" &&
              team.viewer_membership_status !== "pending" &&
              team.viewer_membership_status !== "approved";

            return (
              <article
                key={team.id}
                className="space-y-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold text-[var(--color-text-primary)]">
                        <Link href={`/teams/${team.id}`} className="hover:text-[var(--color-brand-primary)] hover:underline">
                          {team.name}
                        </Link>
                      </h3>
                      <span className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${badge.className}`}>
                        {badge.label}
                      </span>
                      {team.viewer_is_leader && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-[var(--color-brand-primary)]/10 px-2 py-0.5 text-[11px] font-semibold text-[var(--color-brand-primary)]">
                          <Crown className="h-3 w-3" aria-hidden="true" />
                          <span>Đội của bạn (Đội trưởng)</span>
                        </span>
                      )}
                      {!team.viewer_is_leader && team.viewer_membership_status === "approved" && (
                        <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-[var(--color-status-success)] dark:bg-emerald-950/40">
                          Đã tham gia
                        </span>
                      )}
                      {team.viewer_membership_status === "pending" && (
                        <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">
                          Đang chờ đội trưởng duyệt
                        </span>
                      )}
                      {team.skill_match_score !== null && team.skill_match_score !== undefined && (
                        <span className="rounded-md border border-[var(--color-brand-primary)]/30 bg-[var(--color-brand-primary)]/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--color-brand-primary)]">
                          Phù hợp kỹ năng: {team.skill_match_score}%
                        </span>
                      )}
                    </div>
                    {(team.complementary_skills ?? []).length > 0 && (
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                        <span className="text-[var(--color-text-muted)]">Kỹ năng bổ trợ:</span>
                        {(team.complementary_skills ?? []).map((skill) => (
                          <span
                            key={skill}
                            className="rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-[var(--color-status-success)] dark:bg-emerald-950/40"
                          >
                            +{skill}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="mt-1.5 flex items-center gap-2 text-xs text-[var(--color-text-muted)]">
                      <span className="font-mono font-semibold text-[var(--color-text-primary)]">
                        {team.approved_count}/{team.max_members} thành viên
                      </span>
                      <div className="h-1.5 w-28 overflow-hidden rounded-full bg-[var(--color-surface-subtle)]">
                        <div
                          className="h-full bg-[var(--color-brand-primary)] transition-all"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      {team.slots_remaining > 0 && team.status === "recruiting" && (
                        <span>Còn {team.slots_remaining} vị trí</span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <Link
                      href={`/teams/${team.id}`}
                      className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <Printer className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Trang đội / In</span>
                    </Link>
                    {canApply && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setJoiningTeamId(joiningTeamId === team.id ? null : team.id)}
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg bg-[var(--color-brand-primary)] px-3 py-1 text-xs font-semibold text-white dark:text-slate-950"
                      >
                        <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Xin tham gia đội</span>
                      </button>
                    )}
                    {team.viewer_membership_status === "pending" && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleLeaveOrWithdraw(team.id, false)}
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Rút yêu cầu</span>
                      </button>
                    )}
                    {!team.viewer_is_leader && team.viewer_membership_status === "approved" && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleLeaveOrWithdraw(team.id, true)}
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-900/50 dark:text-rose-300"
                      >
                        <UserMinus className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Rời đội</span>
                      </button>
                    )}
                    {(team.viewer_is_leader || user?.role === "admin") && (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => (editingTeamId === team.id ? setEditingTeamId(null) : startEditingTeam(team))}
                          className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                        >
                          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Sửa</span>
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleToggleClosed(team)}
                          className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                        >
                          {team.status === "closed" ? (
                            <>
                              <Unlock className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Mở tuyển</span>
                            </>
                          ) : (
                            <>
                              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Đóng tuyển</span>
                            </>
                          )}
                        </button>
                        {confirmDisbandId === team.id ? (
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handleDisbandTeam(team.id)}
                              className="min-h-8 rounded-lg bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                            >
                              Xác nhận giải tán
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDisbandId(null)}
                              className="min-h-8 rounded-lg border border-[var(--color-border)] px-2 py-1 text-xs text-[var(--color-text-muted)]"
                            >
                              Hủy
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => setConfirmDisbandId(team.id)}
                            className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-900/50 dark:text-rose-300"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Giải tán</span>
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>

                {team.description && (
                  <p className="text-xs leading-relaxed text-[var(--color-text-muted)]">{team.description}</p>
                )}

                {(teamLookingRoles.length > 0 || teamRequiredSkills.length > 0) && (
                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    {teamLookingRoles.map((r) => (
                      <span
                        key={r}
                        className="rounded-full border border-[var(--color-brand-primary)]/30 bg-[var(--color-brand-primary)]/5 px-2 py-0.5 font-medium text-[var(--color-brand-primary)]"
                      >
                        Cần: {r}
                      </span>
                    ))}
                    {teamRequiredSkills.map((sk) => (
                      <span
                        key={sk}
                        className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[var(--color-text-primary)]"
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                )}

                {team.contact_note && (
                  <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/60 px-3 py-2 text-xs text-[var(--color-text-primary)] dark:border-emerald-900/40 dark:bg-emerald-950/20">
                    <span className="font-semibold text-[var(--color-status-success)]">Thông tin liên hệ nội bộ: </span>
                    <span>{team.contact_note}</span>
                  </div>
                )}

                {editingTeamId === team.id && data && (
                  <div className="space-y-2.5 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
                    <div className="grid gap-2 sm:grid-cols-3">
                      <input
                        type="text"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        aria-label="Tên đội mới"
                        className="min-h-8 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-2.5 text-xs sm:col-span-2"
                      />
                      <input
                        type="number"
                        min={Math.max(2, team.approved_count)}
                        max={data.effective_max_members}
                        value={editMaxMembers}
                        onChange={(e) => setEditMaxMembers(Number(e.target.value))}
                        aria-label="Sĩ số tối đa mới"
                        className="min-h-8 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-2.5 font-mono text-xs"
                      />
                    </div>
                    <textarea
                      rows={2}
                      value={editDescription}
                      onChange={(e) => setEditDescription(e.target.value)}
                      placeholder="Mô tả đội..."
                      className="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] p-2 text-xs"
                    />
                    <input
                      type="text"
                      value={editContactNote}
                      onChange={(e) => setEditContactNote(e.target.value)}
                      placeholder="Liên hệ nội bộ..."
                      className="min-h-8 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-2.5 text-xs"
                    />
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingTeamId(null)}
                        className="min-h-8 rounded-lg border border-[var(--color-border)] px-2.5 text-xs"
                      >
                        Hủy
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleSaveEditTeam(team.id)}
                        className="min-h-8 rounded-lg bg-[var(--color-brand-primary)] px-3 text-xs font-semibold text-white dark:text-slate-950"
                      >
                        Lưu thay đổi
                      </button>
                    </div>
                  </div>
                )}

                {joiningTeamId === team.id && (
                  <div className="space-y-2.5 rounded-lg border border-[var(--color-brand-primary)]/40 bg-[var(--color-surface)] p-3">
                    <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                      Gửi yêu cầu tham gia đội &ldquo;{team.name}&rdquo; (đính kèm tự động Hồ sơ Mini-CV của bạn)
                    </p>
                    <input
                      type="text"
                      maxLength={80}
                      value={joinPosition}
                      onChange={(e) => setJoinPosition(e.target.value)}
                      placeholder="Vị trí ứng tuyển (ví dụ: AI / ML Engineer, Frontend...)"
                      className="min-h-9 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-xs"
                    />
                    <textarea
                      rows={2}
                      maxLength={500}
                      value={joinMessage}
                      onChange={(e) => setJoinMessage(e.target.value)}
                      placeholder="Giới thiệu ngắn về kỹ năng, thời gian rảnh và đóng góp dự kiến..."
                      className="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] p-2.5 text-xs"
                    />
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setJoiningTeamId(null)}
                        className="min-h-8 rounded-lg border border-[var(--color-border)] px-3 text-xs text-[var(--color-text-muted)]"
                      >
                        Hủy
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleSubmitJoin(team.id)}
                        className="inline-flex min-h-8 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-3 text-xs font-semibold text-white dark:text-slate-950"
                      >
                        <Send className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Gửi yêu cầu</span>
                      </button>
                    </div>
                  </div>
                )}

                <div className="space-y-1.5 border-t border-[var(--color-border)] pt-2.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                    Thành viên chính thức
                  </p>
                  <ul className="space-y-1.5">
                    {teamMembers.map((m) => {
                      const memberSkills = m.skills ?? [];
                      return (
                      <li
                        key={m.membership_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[var(--color-surface)] px-3 py-2 text-xs"
                      >
                        <div className="space-y-0.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-semibold text-[var(--color-text-primary)]">{m.full_name}</span>
                            {m.member_role === "leader" && (
                              <span className="rounded bg-[var(--color-brand-primary)]/10 px-1.5 py-0.5 text-[10px] font-semibold text-[var(--color-brand-primary)]">
                                Đội trưởng
                              </span>
                            )}
                            {m.student_or_staff_id && (
                              <span className="font-mono text-[11px] text-[var(--color-text-muted)]">
                                {m.student_or_staff_id}
                              </span>
                            )}
                            {m.major && <span className="text-[11px] text-[var(--color-text-muted)]">• {m.major}</span>}
                            {m.desired_position && m.member_role !== "leader" && (
                              <span className="text-[11px] text-[var(--color-brand-primary)]">({m.desired_position})</span>
                            )}
                          </div>
                          {memberSkills.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {memberSkills.slice(0, 6).map((sk) => (
                                <span
                                  key={sk}
                                  className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--color-text-muted)]"
                                >
                                  {sk}
                                </span>
                              ))}
                            </div>
                          )}
                          {m.email && (
                            <p className="font-mono text-[11px] text-[var(--color-text-muted)]">{m.email}</p>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5">
                          {user && m.has_uploaded_cv && (
                            <button
                              type="button"
                              onClick={() => void handleDownloadCv(m)}
                              className="inline-flex min-h-7 items-center gap-1 rounded border border-[var(--color-border)] px-2 py-0.5 text-[11px] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                            >
                              <FileText className="h-3 w-3" aria-hidden="true" />
                              <span>CV PDF</span>
                            </button>
                          )}
                          {m.cv_url && (
                            <a
                              href={m.cv_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex min-h-7 items-center gap-1 rounded border border-[var(--color-border)] px-2 py-0.5 text-[11px] text-[var(--color-brand-primary)] hover:underline"
                            >
                              <span>Link CV</span>
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            </a>
                          )}
                          {(team.viewer_is_leader || user?.role === "admin") && m.member_role !== "leader" && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handleMemberAction(team.id, m.membership_id, "remove")}
                              className="inline-flex min-h-7 items-center gap-1 rounded border border-rose-200 px-2 py-0.5 text-[11px] text-rose-600 hover:bg-rose-50 dark:border-rose-900/50 dark:text-rose-300"
                            >
                              <UserMinus className="h-3 w-3" aria-hidden="true" />
                              <span>Mời rời</span>
                            </button>
                          )}
                        </div>
                      </li>
                      );
                    })}
                  </ul>
                </div>

                {(team.viewer_is_leader || user?.role === "admin") && teamPending.length > 0 && (
                  <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50/50 p-3 dark:border-amber-900/50 dark:bg-amber-950/20">
                    <p className="text-xs font-semibold text-amber-800 dark:text-amber-300">
                      Yêu cầu chờ duyệt ({teamPending.length})
                    </p>
                    <div className="space-y-2">
                      {teamPending.map((req) => {
                        const reqSkills = req.skills ?? [];
                        return (
                        <div
                          key={req.membership_id}
                          className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-2.5 text-xs"
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-semibold text-[var(--color-text-primary)]">{req.full_name}</span>
                              {req.student_or_staff_id && (
                                <span className="font-mono text-[11px] text-[var(--color-text-muted)]">
                                  {req.student_or_staff_id}
                                </span>
                              )}
                              {req.major && (
                                <span className="text-[11px] text-[var(--color-text-muted)]">
                                  • {req.major} {req.academic_year ? `(${req.academic_year})` : ""}
                                </span>
                              )}
                              <span className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-brand-primary)]">
                                Hồ sơ {req.completeness_pct}%
                              </span>
                            </div>
                            {req.desired_position && (
                              <p className="text-[11px] font-medium text-[var(--color-brand-primary)]">
                                Vị trí mong muốn: {req.desired_position}
                              </p>
                            )}
                            {req.join_message && (
                              <p className="text-[11px] italic text-[var(--color-text-muted)]">
                                &ldquo;{req.join_message}&rdquo;
                              </p>
                            )}
                            {reqSkills.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {reqSkills.map((sk) => (
                                  <span
                                    key={sk}
                                    className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--color-text-primary)]"
                                  >
                                    {sk}
                                  </span>
                                ))}
                              </div>
                            )}
                            <div className="flex flex-wrap items-center gap-2 pt-0.5">
                              {req.has_uploaded_cv && (
                                <button
                                  type="button"
                                  onClick={() => void handleDownloadCv(req)}
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--color-brand-primary)] hover:underline"
                                >
                                  <FileText className="h-3 w-3" aria-hidden="true" />
                                  <span>Xem CV PDF</span>
                                </button>
                              )}
                              {req.cv_url && (
                                <a
                                  href={req.cv_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--color-brand-primary)] hover:underline"
                                >
                                  <span>Xem Link CV</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={isBusy || team.status === "closed" || team.approved_count >= team.max_members}
                              onClick={() => void handleMemberAction(team.id, req.membership_id, "approve")}
                              className="inline-flex min-h-8 items-center gap-1 rounded-lg bg-[var(--color-status-success)] px-2.5 py-1 text-xs font-semibold text-white disabled:opacity-50"
                            >
                              <Check className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Duyệt</span>
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handleMemberAction(team.id, req.membership_id, "reject")}
                              className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-900/50 dark:text-rose-300"
                            >
                              <X className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Từ chối</span>
                            </button>
                          </div>
                        </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
