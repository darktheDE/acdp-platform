"""Competition Team Formation & Join Request OLTP router (TASK-SRV-02, pure PostgreSQL ACID — zero AI)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import duckdb
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from acdp.api.db.models import CompetitionTeam, TeamMembership, User, UserProfile
from acdp.api.db.postgres import get_db_session
from acdp.api.dependencies import get_current_user, get_duckdb, get_optional_user
from acdp.api.routers.profile import _compute_completeness
from acdp.api.schemas.teams import (
    DEFAULT_UNSPECIFIED_MAX_MEMBERS,
    MIN_TEAM_MEMBERS,
    UNSPECIFIED_TEAM_SIZE_CAP,
    CompetitionTeamDTO,
    CompetitionTeamsResponse,
    MyTeamSummaryDTO,
    TeamCreateRequest,
    TeamJoinRequest,
    TeamMemberActionRequest,
    TeamMemberDTO,
    TeamSummaryResponse,
    TeamUpdateRequest,
)
from acdp.api.services.gold_queries import fetch_competition_detail, fetch_competition_team_constraints
from acdp.api.services.team_matching import compute_team_skill_match

router = APIRouter(tags=["Teams"])


def _effective_cap(gold_team_size_max: int | None) -> int:
    if gold_team_size_max == 1:
        return 1
    if gold_team_size_max is not None and gold_team_size_max >= MIN_TEAM_MEMBERS:
        return min(gold_team_size_max, 20)
    return UNSPECIFIED_TEAM_SIZE_CAP


def _to_member_dto(
    membership: TeamMembership,
    user: User,
    profile: UserProfile | None,
    *,
    viewer: User | None,
    can_view_contact: bool,
) -> TeamMemberDTO:
    pct, _ = _compute_completeness(user, profile)
    has_uploaded_cv = bool(profile and profile.cv_storage_key)
    can_view_phone = viewer is not None and (viewer.id == user.id or viewer.role in {"lecturer", "admin"})
    return TeamMemberDTO(
        membership_id=membership.id,
        user_id=user.id,
        member_role=membership.member_role,  # type: ignore[arg-type]
        status=membership.status,  # type: ignore[arg-type]
        desired_position=membership.desired_position,
        join_message=membership.join_message,
        full_name=user.full_name,
        student_or_staff_id=user.student_or_staff_id,
        email=user.email if can_view_contact else None,
        phone=(profile.phone if profile else None) if can_view_phone else None,
        faculty=profile.faculty if profile else None,
        major=profile.major if profile else None,
        academic_year=profile.academic_year if profile else None,
        skills=list(profile.skills_json) if profile else [],
        preferred_roles=list(profile.preferred_roles_json) if profile else [],
        cv_url=profile.cv_url if profile else None,
        has_uploaded_cv=has_uploaded_cv,
        cv_filename=profile.cv_filename if profile else None,
        cv_download_path=f"/api/v1/profile/{user.id}/cv" if has_uploaded_cv else None,
        bio=profile.bio if profile else None,
        achievements_summary=profile.achievements_summary if profile else None,
        github_url=profile.github_url if profile else None,
        linkedin_url=profile.linkedin_url if profile else None,
        completeness_pct=pct,
        joined_at=membership.created_at,
        reviewed_at=membership.reviewed_at,
    )


def _build_team_dto(
    team: CompetitionTeam,
    rows: list[tuple[TeamMembership, User, UserProfile | None]],
    viewer: User | None,
    *,
    viewer_profile: UserProfile | None = None,
    competition_skills: list[str] | None = None,
) -> CompetitionTeamDTO:
    is_leader = viewer is not None and viewer.id == team.leader_user_id
    is_privileged = viewer is not None and viewer.role in {"lecturer", "admin"}
    is_admin = viewer is not None and viewer.role == "admin"

    viewer_membership: TeamMembership | None = None
    approved_rows: list[tuple[TeamMembership, User, UserProfile | None]] = []
    pending_rows: list[tuple[TeamMembership, User, UserProfile | None]] = []

    for membership, user, profile in rows:
        if viewer is not None and membership.user_id == viewer.id:
            viewer_membership = membership
        if membership.status == "approved":
            approved_rows.append((membership, user, profile))
        elif membership.status == "pending":
            pending_rows.append((membership, user, profile))

    is_approved_member = viewer_membership is not None and viewer_membership.status == "approved"
    can_view_contact = is_leader or is_approved_member or is_privileged
    can_view_pending = is_leader or is_admin

    approved_rows.sort(key=lambda item: (0 if item[0].member_role == "leader" else 1, item[0].created_at))
    pending_rows.sort(key=lambda item: item[0].created_at)

    approved_count = len(approved_rows)
    pending_count = len(pending_rows)
    slots_remaining = max(0, team.max_members - approved_count)

    match_score: int | None = None
    complementary_skills: list[str] = []
    matched_skills: list[str] = []
    missing_team_skills: list[str] = []
    if viewer_profile is not None:
        existing_skills: list[str] = []
        for _m, u, p in approved_rows:
            if viewer is not None and u.id == viewer.id:
                continue
            if p is not None and p.skills_json:
                existing_skills.extend(p.skills_json)
        match = compute_team_skill_match(
            viewer_skills=list(viewer_profile.skills_json or []),
            viewer_roles=list(viewer_profile.preferred_roles_json or []),
            team_required_skills=list(team.required_skills_json or []),
            team_looking_roles=list(team.looking_for_roles_json or []),
            existing_member_skills=existing_skills,
            competition_skills=competition_skills,
        )
        match_score = match.match_score
        complementary_skills = match.complementary_skills
        matched_skills = match.matched_skills
        missing_team_skills = match.missing_team_skills

    return CompetitionTeamDTO(
        id=team.id,
        competition_key=team.competition_key,
        competition_name=team.competition_name_snapshot,
        name=team.name,
        leader_user_id=team.leader_user_id,
        description=team.description,
        looking_for_roles=list(team.looking_for_roles_json),
        required_skills=list(team.required_skills_json),
        contact_note=team.contact_note if can_view_contact else None,
        max_members=team.max_members,
        gold_team_size_min=team.gold_team_size_min,
        gold_team_size_max=team.gold_team_size_max,
        status=team.status,  # type: ignore[arg-type]
        approved_count=approved_count,
        pending_count=pending_count,
        slots_remaining=slots_remaining,
        viewer_membership_id=viewer_membership.id if viewer_membership else None,
        viewer_membership_status=viewer_membership.status if viewer_membership else None,  # type: ignore[arg-type]
        viewer_is_leader=is_leader,
        skill_match_score=match_score,
        complementary_skills=complementary_skills,
        matched_skills=matched_skills,
        missing_team_skills=missing_team_skills,
        members=[
            _to_member_dto(m, u, p, viewer=viewer, can_view_contact=can_view_contact)
            for m, u, p in approved_rows
        ],
        pending_requests=[
            _to_member_dto(m, u, p, viewer=viewer, can_view_contact=True)
            for m, u, p in pending_rows
        ]
        if can_view_pending
        else [],
        created_at=team.created_at,
        updated_at=team.updated_at,
    )


async def _load_team_rows(
    db: AsyncSession, team_ids: list[UUID]
) -> dict[UUID, list[tuple[TeamMembership, User, UserProfile | None]]]:
    if not team_ids:
        return {}
    stmt = (
        select(TeamMembership, User, UserProfile)
        .join(User, User.id == TeamMembership.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(TeamMembership.team_id.in_(team_ids))  # type: ignore[attr-defined]
    )
    result = await db.execute(stmt)
    grouped: dict[UUID, list[tuple[TeamMembership, User, UserProfile | None]]] = {tid: [] for tid in team_ids}
    for membership, user, profile in result.all():
        grouped.setdefault(membership.team_id, []).append((membership, user, profile))
    return grouped


async def _fetch_single_team_dto(
    db: AsyncSession, team: CompetitionTeam, viewer: User | None
) -> CompetitionTeamDTO:
    grouped = await _load_team_rows(db, [team.id])
    return _build_team_dto(team, grouped.get(team.id, []), viewer)


async def _count_approved_members(db: AsyncSession, team_id: UUID) -> int:
    res = await db.execute(
        select(func.count())
        .select_from(TeamMembership)
        .where(TeamMembership.team_id == team_id, TeamMembership.status == "approved")
    )
    return int(res.scalar_one() or 0)


async def _user_active_team_id(db: AsyncSession, user_id: UUID, competition_key: str) -> UUID | None:
    res = await db.execute(
        select(TeamMembership.team_id).where(
            TeamMembership.user_id == user_id,
            TeamMembership.competition_key == competition_key,
            TeamMembership.status == "approved",
        )
    )
    return res.scalars().first()


async def _load_viewer_profile(db: AsyncSession, viewer: User | None) -> UserProfile | None:
    if viewer is None:
        return None
    res = await db.execute(select(UserProfile).where(UserProfile.user_id == viewer.id))
    return res.scalars().first()


@router.get("/competitions/{competition_key}/teams", response_model=CompetitionTeamsResponse)
async def list_competition_teams(
    competition_key: str,
    viewer: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db_session),
    con: duckdb.DuckDBPyConnection = Depends(get_duckdb),
) -> CompetitionTeamsResponse:
    """List teams for a competition paired with Gold team-size constraints and privacy filtering."""
    constraint = fetch_competition_team_constraints(con, competition_key)
    if constraint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy cuộc thi '{competition_key}'.",
        )

    is_solo_only = constraint.team_size_max == 1
    effective_max = _effective_cap(constraint.team_size_max)

    comp_detail = fetch_competition_detail(con, competition_key)
    comp_skills = list(comp_detail.required_skills) if comp_detail is not None else None
    viewer_profile = await _load_viewer_profile(db, viewer)

    team_res = await db.execute(
        select(CompetitionTeam)
        .where(CompetitionTeam.competition_key == competition_key)
        .order_by(CompetitionTeam.created_at.desc())
    )
    teams = list(team_res.scalars().all())
    grouped = await _load_team_rows(db, [t.id for t in teams])

    dtos = [
        _build_team_dto(
            t,
            grouped.get(t.id, []),
            viewer,
            viewer_profile=viewer_profile,
            competition_skills=comp_skills,
        )
        for t in teams
    ]
    if viewer_profile is not None and any(d.skill_match_score is not None for d in dtos):
        dtos.sort(
            key=lambda d: (
                0 if d.status == "recruiting" else 1,
                -(d.skill_match_score if d.skill_match_score is not None else -1),
                -d.created_at.timestamp(),
            )
        )
    viewer_active_team_id = (
        await _user_active_team_id(db, viewer.id, competition_key) if viewer is not None else None
    )

    return CompetitionTeamsResponse(
        competition_key=constraint.competition_key,
        competition_name=constraint.name,
        gold_team_size_min=constraint.team_size_min,
        gold_team_size_max=constraint.team_size_max,
        effective_max_members=effective_max,
        team_profile=constraint.team_profile,
        is_solo_only=is_solo_only,
        viewer_active_team_id=viewer_active_team_id,
        teams=dtos,
    )


@router.post(
    "/competitions/{competition_key}/teams",
    response_model=CompetitionTeamDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_competition_team(
    competition_key: str,
    payload: TeamCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    con: duckdb.DuckDBPyConnection = Depends(get_duckdb),
) -> CompetitionTeamDTO:
    """Create a new team on a competition after validating Gold team_size_max and one-team-per-contest ACID rule."""
    # Query DuckDB Gold BEFORE opening PG row writes/locks
    constraint = fetch_competition_team_constraints(con, competition_key)
    if constraint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy cuộc thi '{competition_key}' trong hệ thống.",
        )

    if constraint.team_size_max == 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cuộc thi này thi theo hình thức cá nhân (tối đa 1 người), không hỗ trợ lập đội.",
        )

    allowed_max = _effective_cap(constraint.team_size_max)
    requested_max = (
        payload.max_members
        if payload.max_members is not None
        else (
            constraint.team_size_max
            if constraint.team_size_max is not None and constraint.team_size_max >= MIN_TEAM_MEMBERS
            else DEFAULT_UNSPECIFIED_MAX_MEMBERS
        )
    )
    if requested_max < MIN_TEAM_MEMBERS or requested_max > allowed_max:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Số thành viên tối đa phải nằm trong khoảng {MIN_TEAM_MEMBERS}–{allowed_max} theo thể lệ cuộc thi.",
        )

    if await _user_active_team_id(db, current_user.id, competition_key) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bạn đã là thành viên chính thức của một đội trong cuộc thi này.",
        )

    dup_res = await db.execute(
        select(CompetitionTeam.id).where(
            CompetitionTeam.competition_key == competition_key,
            func.lower(CompetitionTeam.name) == payload.name.lower(),
        )
    )
    if dup_res.scalars().first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tên đội này đã tồn tại trong cuộc thi.",
        )

    now = datetime.now(UTC)
    team = CompetitionTeam(
        competition_key=constraint.competition_key,
        competition_name_snapshot=constraint.name,
        name=payload.name,
        leader_user_id=current_user.id,
        description=payload.description,
        looking_for_roles_json=payload.looking_for_roles,
        required_skills_json=payload.required_skills,
        contact_note=payload.contact_note,
        max_members=requested_max,
        gold_team_size_min=constraint.team_size_min,
        gold_team_size_max=constraint.team_size_max,
        status="recruiting",
        created_at=now,
        updated_at=now,
    )
    db.add(team)
    try:
        await db.flush()
        leader_membership = TeamMembership(
            team_id=team.id,
            competition_key=constraint.competition_key,
            user_id=current_user.id,
            member_role="leader",
            desired_position="Team Leader",
            status="approved",
            reviewed_by_user_id=current_user.id,
            reviewed_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(leader_membership)
        await db.execute(
            update(TeamMembership)
            .where(
                TeamMembership.user_id == current_user.id,
                TeamMembership.competition_key == constraint.competition_key,
                TeamMembership.status == "pending",
            )
            .values(status="withdrawn", updated_at=now)
        )
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Không thể tạo đội do trùng tên đội hoặc bạn đã thuộc một đội khác trong cuộc thi này.",
        ) from err

    await db.refresh(team)
    return await _fetch_single_team_dto(db, team, current_user)


@router.get("/teams/my", response_model=list[MyTeamSummaryDTO])
async def list_my_teams(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[MyTeamSummaryDTO]:
    """List teams where the authenticated student is an approved member/leader or has a pending request."""
    stmt = (
        select(TeamMembership, CompetitionTeam)
        .join(CompetitionTeam, CompetitionTeam.id == TeamMembership.team_id)
        .where(
            TeamMembership.user_id == current_user.id,
            TeamMembership.status.in_(["approved", "pending"]),  # type: ignore[attr-defined]
        )
        .order_by(CompetitionTeam.updated_at.desc())
    )
    rows = list((await db.execute(stmt)).all())
    if not rows:
        return []

    team_ids = [team.id for _, team in rows]
    counts_stmt = (
        select(TeamMembership.team_id, TeamMembership.status, func.count())
        .where(
            TeamMembership.team_id.in_(team_ids),  # type: ignore[attr-defined]
            TeamMembership.status.in_(["approved", "pending"]),  # type: ignore[attr-defined]
        )
        .group_by(TeamMembership.team_id, TeamMembership.status)
    )
    counts_map: dict[tuple[UUID, str], int] = {}
    for tid, st, cnt in (await db.execute(counts_stmt)).all():
        counts_map[(tid, str(st))] = int(cnt or 0)

    return [
        MyTeamSummaryDTO(
            team_id=team.id,
            team_name=team.name,
            competition_key=team.competition_key,
            competition_name=team.competition_name_snapshot,
            team_status=team.status,  # type: ignore[arg-type]
            approved_count=counts_map.get((team.id, "approved"), 0),
            max_members=team.max_members,
            pending_count=counts_map.get((team.id, "pending"), 0),
            my_membership_id=membership.id,
            my_role=membership.member_role,  # type: ignore[arg-type]
            my_status=membership.status,  # type: ignore[arg-type]
            updated_at=team.updated_at,
        )
        for membership, team in rows
    ]


@router.get("/teams/{team_id}", response_model=CompetitionTeamDTO)
async def get_team_detail(
    team_id: UUID,
    viewer: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db_session),
) -> CompetitionTeamDTO:
    """Return full team detail with privacy-aware member Mini-CV profiles (ready for TASK-SRV-03)."""
    res = await db.execute(select(CompetitionTeam).where(CompetitionTeam.id == team_id))
    team = res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")
    viewer_profile = await _load_viewer_profile(db, viewer)
    grouped = await _load_team_rows(db, [team.id])
    return _build_team_dto(team, grouped.get(team.id, []), viewer, viewer_profile=viewer_profile)


@router.get("/teams/{team_id}/summary", response_model=TeamSummaryResponse)
async def get_team_summary(
    team_id: UUID,
    viewer: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db_session),
    con: duckdb.DuckDBPyConnection = Depends(get_duckdb),
) -> TeamSummaryResponse:
    """Return aggregated team + Gold competition summary for the /teams/[teamId] print/advisor page."""
    res = await db.execute(select(CompetitionTeam).where(CompetitionTeam.id == team_id))
    team = res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")

    team_dto = await _fetch_single_team_dto(db, team, viewer)
    competition = fetch_competition_detail(con, team.competition_key)
    return TeamSummaryResponse(
        team=team_dto,
        competition=competition,
        is_competition_archived=competition is None,
        generated_at=datetime.now(UTC),
    )


@router.patch("/teams/{team_id}", response_model=CompetitionTeamDTO)
async def update_team(
    team_id: UUID,
    payload: TeamUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    con: duckdb.DuckDBPyConnection = Depends(get_duckdb),
) -> CompetitionTeamDTO:
    """Update team details, max_members, or recruiting/closed state (leader or admin only)."""
    # Pre-fetch Gold constraints before acquiring PG row lock
    pre_res = await db.execute(
        select(CompetitionTeam.competition_key).where(CompetitionTeam.id == team_id)
    )
    comp_key = pre_res.scalars().first()
    if comp_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")
    constraint = fetch_competition_team_constraints(con, comp_key)

    res = await db.execute(
        select(CompetitionTeam).where(CompetitionTeam.id == team_id).with_for_update()
    )
    team = res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")

    if current_user.id != team.leader_user_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ đội trưởng hoặc quản trị viên mới có quyền chỉnh sửa thông tin đội.",
        )

    approved_count = await _count_approved_members(db, team.id)
    gold_max = constraint.team_size_max if constraint else team.gold_team_size_max
    allowed_max = _effective_cap(gold_max)

    fields_set = payload.model_fields_set
    if "max_members" in fields_set and payload.max_members is not None:
        if payload.max_members < approved_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Số thành viên tối đa ({payload.max_members}) không thể nhỏ hơn sĩ số hiện tại ({approved_count}).",
            )
        if payload.max_members < MIN_TEAM_MEMBERS or payload.max_members > allowed_max:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Số thành viên tối đa phải nằm trong khoảng {MIN_TEAM_MEMBERS}–{allowed_max}.",
            )
        team.max_members = payload.max_members

    if "name" in fields_set and payload.name is not None:
        dup_res = await db.execute(
            select(CompetitionTeam.id).where(
                CompetitionTeam.competition_key == team.competition_key,
                func.lower(CompetitionTeam.name) == payload.name.lower(),
                CompetitionTeam.id != team.id,
            )
        )
        if dup_res.scalars().first() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Tên đội này đã tồn tại trong cuộc thi.",
            )
        team.name = payload.name

    if "description" in fields_set:
        team.description = payload.description
    if "looking_for_roles" in fields_set and payload.looking_for_roles is not None:
        team.looking_for_roles_json = payload.looking_for_roles
    if "required_skills" in fields_set and payload.required_skills is not None:
        team.required_skills_json = payload.required_skills
    if "contact_note" in fields_set:
        team.contact_note = payload.contact_note

    if payload.status == "closed":
        team.status = "closed"
    elif payload.status == "recruiting":
        if approved_count >= team.max_members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Đội đã đủ thành viên, hãy tăng sĩ số tối đa trước khi mở tuyển lại.",
            )
        team.status = "recruiting"
    elif team.status != "closed":
        team.status = "full" if approved_count >= team.max_members else "recruiting"

    team.updated_at = datetime.now(UTC)
    db.add(team)
    try:
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tên đội bị trùng trong cùng cuộc thi.",
        ) from err

    await db.refresh(team)
    return await _fetch_single_team_dto(db, team, current_user)


@router.delete("/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team(
    team_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    """Disband a competition team (leader or admin only; cascades memberships)."""
    res = await db.execute(select(CompetitionTeam).where(CompetitionTeam.id == team_id))
    team = res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")
    if current_user.id != team.leader_user_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ đội trưởng hoặc quản trị viên mới có quyền giải tán đội.",
        )
    await db.delete(team)
    await db.commit()


@router.post("/teams/{team_id}/join", response_model=CompetitionTeamDTO, status_code=status.HTTP_201_CREATED)
async def request_join_team(
    team_id: UUID,
    payload: TeamJoinRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CompetitionTeamDTO:
    """Submit or re-open a student's join request for a recruiting team."""
    team_res = await db.execute(
        select(CompetitionTeam).where(CompetitionTeam.id == team_id).with_for_update()
    )
    team = team_res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")

    active_team_id = await _user_active_team_id(db, current_user.id, team.competition_key)
    if active_team_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bạn đã thuộc một đội chính thức trong cuộc thi này.",
        )

    approved_count = await _count_approved_members(db, team.id)
    if team.status != "recruiting" or approved_count >= team.max_members:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Đội hiện không nhận thêm yêu cầu tham gia.",
        )

    existing_res = await db.execute(
        select(TeamMembership).where(
            TeamMembership.team_id == team.id,
            TeamMembership.user_id == current_user.id,
        )
    )
    existing = existing_res.scalars().first()
    now = datetime.now(UTC)

    if existing is not None:
        if existing.status == "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bạn đã là thành viên của đội này.",
            )
        if existing.status == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bạn đã gửi yêu cầu tham gia đội này và đang chờ duyệt.",
            )
        existing.status = "pending"
        existing.member_role = "member"
        existing.desired_position = payload.desired_position
        existing.join_message = payload.join_message
        existing.reviewed_by_user_id = None
        existing.reviewed_at = None
        existing.updated_at = now
        db.add(existing)
    else:
        db.add(
            TeamMembership(
                team_id=team.id,
                competition_key=team.competition_key,
                user_id=current_user.id,
                member_role="member",
                desired_position=payload.desired_position,
                join_message=payload.join_message,
                status="pending",
                created_at=now,
                updated_at=now,
            )
        )

    await db.commit()
    return await _fetch_single_team_dto(db, team, current_user)


@router.post("/teams/{team_id}/leave", response_model=CompetitionTeamDTO)
async def leave_or_withdraw_team(
    team_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CompetitionTeamDTO:
    """Withdraw a pending request or leave an approved non-leader team membership."""
    team_res = await db.execute(
        select(CompetitionTeam).where(CompetitionTeam.id == team_id).with_for_update()
    )
    team = team_res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")

    mem_res = await db.execute(
        select(TeamMembership).where(
            TeamMembership.team_id == team.id,
            TeamMembership.user_id == current_user.id,
        )
    )
    membership = mem_res.scalars().first()
    if membership is None or membership.status not in {"pending", "approved"}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bạn không có yêu cầu chờ duyệt hoặc tư cách thành viên trong đội này.",
        )

    if membership.member_role == "leader":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Đội trưởng không thể rời đội; hãy sử dụng chức năng Giải tán đội.",
        )

    was_approved = membership.status == "approved"
    now = datetime.now(UTC)
    membership.status = "withdrawn"
    membership.updated_at = now
    db.add(membership)

    if was_approved and team.status == "full":
        await db.flush()
        remaining = await _count_approved_members(db, team.id)
        if remaining < team.max_members:
            team.status = "recruiting"
            team.updated_at = now
            db.add(team)

    await db.commit()
    await db.refresh(team)
    return await _fetch_single_team_dto(db, team, current_user)


@router.patch("/teams/{team_id}/members/{membership_id}", response_model=CompetitionTeamDTO)
async def review_or_remove_team_member(
    team_id: UUID,
    membership_id: UUID,
    payload: TeamMemberActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CompetitionTeamDTO:
    """Approve/reject a join request or remove an approved member under PostgreSQL row-level locking."""
    team_res = await db.execute(
        select(CompetitionTeam).where(CompetitionTeam.id == team_id).with_for_update()
    )
    team = team_res.scalars().first()
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đội thi.")

    if current_user.id != team.leader_user_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ đội trưởng hoặc quản trị viên mới có quyền duyệt thành viên.",
        )

    mem_res = await db.execute(
        select(TeamMembership).where(
            TeamMembership.id == membership_id,
            TeamMembership.team_id == team.id,
        )
    )
    target = mem_res.scalars().first()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy yêu cầu hoặc thành viên trong đội này.",
        )

    now = datetime.now(UTC)
    approved_count = await _count_approved_members(db, team.id)

    if payload.action == "approve":
        if target.status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Chỉ có thể duyệt các yêu cầu đang ở trạng thái chờ duyệt.",
            )
        if team.status == "closed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Đội đã đóng tuyển thành viên.",
            )
        if approved_count >= team.max_members:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Đội đã đạt số lượng thành viên tối đa.",
            )
        other_active = await _user_active_team_id(db, target.user_id, team.competition_key)
        if other_active is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Sinh viên này đã là thành viên chính thức của một đội khác trong cuộc thi.",
            )

        target.status = "approved"
        target.reviewed_by_user_id = current_user.id
        target.reviewed_at = now
        target.updated_at = now
        db.add(target)

        try:
            await db.flush()
        except IntegrityError as err:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Sinh viên này đã gia nhập một đội khác cùng thời điểm.",
            ) from err

        # Auto-withdraw any remaining pending join requests for this student on the same competition
        await db.execute(
            update(TeamMembership)
            .where(
                TeamMembership.user_id == target.user_id,
                TeamMembership.competition_key == team.competition_key,
                TeamMembership.status == "pending",
                TeamMembership.id != target.id,
            )
            .values(status="withdrawn", updated_at=now)
        )

        if approved_count + 1 >= team.max_members:
            team.status = "full"
            team.updated_at = now
            db.add(team)

    elif payload.action == "reject":
        if target.status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Chỉ có thể từ chối các yêu cầu đang ở trạng thái chờ duyệt.",
            )
        target.status = "rejected"
        target.reviewed_by_user_id = current_user.id
        target.reviewed_at = now
        target.updated_at = now
        db.add(target)

    elif payload.action == "remove":
        if target.status != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Chỉ có thể mời rời đội đối với thành viên đã được duyệt.",
            )
        if target.member_role == "leader":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể xóa đội trưởng khỏi đội.",
            )
        target.status = "removed"
        target.reviewed_by_user_id = current_user.id
        target.reviewed_at = now
        target.updated_at = now
        db.add(target)

        if team.status == "full" and (approved_count - 1) < team.max_members:
            team.status = "recruiting"
            team.updated_at = now
            db.add(team)

    await db.commit()
    await db.refresh(team)
    return await _fetch_single_team_dto(db, team, current_user)
