"""Pydantic v2 DTOs and validators for Competition Team Formation (/api/v1/competitions/*/teams & /api/v1/teams/*)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from acdp.api.schemas.competitions import CompetitionDetailDTO
from acdp.api.schemas.profile import _clean_optional_str, _normalize_tag_list

MIN_TEAM_MEMBERS = 2
DEFAULT_UNSPECIFIED_MAX_MEMBERS = 4
UNSPECIFIED_TEAM_SIZE_CAP = 10


class TeamCreateRequest(BaseModel):
    """Payload for creating a student team on a competition (pure OLTP)."""

    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    looking_for_roles: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    contact_note: str | None = Field(default=None, max_length=300)
    max_members: int | None = Field(default=None, ge=MIN_TEAM_MEMBERS, le=20)

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Tên đội không hợp lệ.")
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Tên đội phải có ít nhất 2 ký tự.")
        return cleaned

    @field_validator("description", "contact_note", mode="before")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        return _clean_optional_str(value)

    @field_validator("looking_for_roles", mode="before")
    @classmethod
    def _validate_roles(cls, value: list[str] | None) -> list[str]:
        return _normalize_tag_list(value or [], max_items=10, max_len=60, label="Vị trí cần tuyển")

    @field_validator("required_skills", mode="before")
    @classmethod
    def _validate_skills(cls, value: list[str] | None) -> list[str]:
        return _normalize_tag_list(value or [], max_items=15, max_len=50, label="Kỹ năng yêu cầu")


class TeamUpdateRequest(BaseModel):
    """Partial update payload for team leader/admin."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    looking_for_roles: list[str] | None = None
    required_skills: list[str] | None = None
    contact_note: str | None = Field(default=None, max_length=300)
    max_members: int | None = Field(default=None, ge=MIN_TEAM_MEMBERS, le=20)
    status: Literal["recruiting", "closed"] | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Tên đội phải có ít nhất 2 ký tự.")
        return cleaned

    @field_validator("description", "contact_note", mode="before")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        return _clean_optional_str(value)

    @field_validator("looking_for_roles", mode="before")
    @classmethod
    def _validate_roles(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tag_list(value, max_items=10, max_len=60, label="Vị trí cần tuyển")

    @field_validator("required_skills", mode="before")
    @classmethod
    def _validate_skills(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tag_list(value, max_items=15, max_len=50, label="Kỹ năng yêu cầu")


class TeamJoinRequest(BaseModel):
    """Payload for a student requesting to join a competition team."""

    desired_position: str | None = Field(default=None, max_length=80)
    join_message: str | None = Field(default=None, max_length=500)

    @field_validator("desired_position", "join_message", mode="before")
    @classmethod
    def _strip_fields(cls, value: str | None) -> str | None:
        return _clean_optional_str(value)


class TeamMemberActionRequest(BaseModel):
    """Leader action on a team membership or pending request."""

    action: Literal["approve", "reject", "remove"]


class TeamMemberDTO(BaseModel):
    """Member or applicant row enriched with Mini-CV profile summary (privacy-aware)."""

    membership_id: UUID
    user_id: UUID
    member_role: Literal["leader", "member"]
    status: Literal["pending", "approved", "rejected", "withdrawn", "removed"]
    desired_position: str | None = None
    join_message: str | None = None
    full_name: str
    student_or_staff_id: str | None = None
    email: str | None = None
    phone: str | None = None
    faculty: str | None = None
    major: str | None = None
    academic_year: str | None = None
    skills: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    cv_url: str | None = None
    has_uploaded_cv: bool = False
    cv_filename: str | None = None
    cv_download_path: str | None = None
    bio: str | None = None
    achievements_summary: str | None = None
    github_url: str | None = None
    linkedin_url: str | None = None
    completeness_pct: int = 0
    joined_at: datetime
    reviewed_at: datetime | None = None


class CompetitionTeamDTO(BaseModel):
    """Full competition team state with members and leader-only pending requests."""

    id: UUID
    competition_key: str
    competition_name: str
    name: str
    leader_user_id: UUID
    description: str | None = None
    looking_for_roles: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    contact_note: str | None = None
    max_members: int
    gold_team_size_min: int | None = None
    gold_team_size_max: int | None = None
    status: Literal["recruiting", "full", "closed"]
    approved_count: int
    pending_count: int
    slots_remaining: int
    viewer_membership_id: UUID | None = None
    viewer_membership_status: Literal["pending", "approved", "rejected", "withdrawn", "removed"] | None = None
    viewer_is_leader: bool = False
    skill_match_score: int | None = None
    complementary_skills: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_team_skills: list[str] = Field(default_factory=list)
    members: list[TeamMemberDTO] = Field(default_factory=list)
    pending_requests: list[TeamMemberDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CompetitionTeamsResponse(BaseModel):
    """Competition-scoped team directory paired with Gold layer team-size constraints."""

    competition_key: str
    competition_name: str
    gold_team_size_min: int | None = None
    gold_team_size_max: int | None = None
    effective_max_members: int
    team_profile: str | None = None
    is_solo_only: bool = False
    viewer_active_team_id: UUID | None = None
    teams: list[CompetitionTeamDTO] = Field(default_factory=list)


class MyTeamSummaryDTO(BaseModel):
    """Compact summary of a team where the authenticated user is approved or pending."""

    team_id: UUID
    team_name: str
    competition_key: str
    competition_name: str
    team_status: Literal["recruiting", "full", "closed"]
    approved_count: int
    max_members: int
    pending_count: int
    my_membership_id: UUID
    my_role: Literal["leader", "member"]
    my_status: Literal["pending", "approved", "rejected", "withdrawn", "removed"]
    updated_at: datetime


class TeamSummaryResponse(BaseModel):
    """Aggregated Team + Competition summary payload for /teams/[teamId] (TASK-SRV-03)."""

    team: CompetitionTeamDTO
    competition: CompetitionDetailDTO | None = None
    is_competition_archived: bool = False
    generated_at: datetime
