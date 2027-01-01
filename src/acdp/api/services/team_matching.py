"""Skill-Vector Complementarity Team Matching (pure stdlib, zero external AI deps)."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field

_SKILL_ALIAS_MAP: dict[str, str] = {
    "ml": "machine learning",
    "hoc may": "machine learning",
    "dl": "deep learning",
    "hoc sau": "deep learning",
    "ai": "artificial intelligence",
    "tri tue nhan tao": "artificial intelligence",
    "ds": "data science",
    "khoa hoc du lieu": "data science",
    "de": "data engineering",
    "ky thuat du lieu": "data engineering",
    "cv": "computer vision",
    "thi giac may tinh": "computer vision",
    "nlp": "natural language processing",
    "fe": "frontend",
    "front end": "frontend",
    "be": "backend",
    "back end": "backend",
    "k8s": "kubernetes",
    "py": "python",
    "ts": "typescript",
    "js": "javascript",
    "reactjs": "react",
    "nextjs": "next js",
    "postgres": "postgresql",
    "sql server": "sql",
    "ui ux": "ui ux",
    "ui/ux": "ui ux",
}


def _fold_text(text: str) -> str:
    replaced = (text or "").replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", replaced)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
    cleaned = re.sub(r"[^a-z0-9+#.\s/]+", " ", ascii_only)
    return re.sub(r"\s+", " ", cleaned).strip()


def _normalize_skill(raw: str) -> str:
    folded = _fold_text(raw).replace("/", " ")
    folded = re.sub(r"\s+", " ", folded).strip()
    if not folded:
        return ""
    return _SKILL_ALIAS_MAP.get(folded, folded)


def _normalize_role(raw: str) -> str:
    folded = _fold_text(raw).replace("/", " ")
    return re.sub(r"\s+", " ", folded).strip()


def _cosine_binary(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / math.sqrt(len(a) * len(b))


def _build_display_map(raw_items: list[str], normalizer) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for item in raw_items:
        label = (item or "").strip()
        if not label:
            continue
        norm = normalizer(label)
        if norm and norm not in mapping:
            mapping[norm] = label
    return mapping


@dataclass(frozen=True)
class TeamSkillMatch:
    """Computed complementarity score between a student profile and a team's skill gap."""

    match_score: int | None = None
    complementary_skills: list[str] = field(default_factory=list)
    matched_skills: list[str] = field(default_factory=list)
    missing_team_skills: list[str] = field(default_factory=list)


def compute_team_skill_match(
    *,
    viewer_skills: list[str],
    viewer_roles: list[str],
    team_required_skills: list[str],
    team_looking_roles: list[str],
    existing_member_skills: list[str],
    competition_skills: list[str] | None = None,
) -> TeamSkillMatch:
    """Compute 0-100 skill-vector complementarity score against the team's uncovered skill gap."""
    u_map = _build_display_map(viewer_skills, _normalize_skill)
    u_roles = {_normalize_role(r) for r in viewer_roles if _normalize_role(r)}

    if not u_map and not u_roles:
        return TeamSkillMatch(match_score=None)

    raw_target = team_required_skills if team_required_skills else (competition_skills or [])
    r_map = _build_display_map(raw_target, _normalize_skill)
    c_map = _build_display_map(existing_member_skills, _normalize_skill)
    t_roles = {_normalize_role(r) for r in team_looking_roles if _normalize_role(r)}

    u_set = set(u_map.keys())
    r_set = set(r_map.keys())
    c_set = set(c_map.keys())
    g_set = r_set - c_set  # Uncovered skill gap vector g = max(r - c, 0)

    matched_keys = sorted(u_set & r_set)
    comp_keys = sorted((u_set & g_set) if g_set else (u_set - c_set))
    missing_keys = sorted(g_set)

    role_fit = (len(u_roles & t_roles) / len(t_roles)) if (u_roles and t_roles) else 0.0
    cos_ur = _cosine_binary(u_set, r_set)
    cos_ug = _cosine_binary(u_set, g_set)

    if r_set and u_set:
        if g_set:
            if t_roles:
                score = 0.55 * cos_ug + 0.25 * cos_ur + 0.20 * role_fit
            else:
                score = 0.70 * cos_ug + 0.30 * cos_ur
        else:
            novelty = len(u_set - c_set) / len(u_set)
            if t_roles:
                score = 0.50 * cos_ur + 0.30 * novelty + 0.20 * role_fit
            else:
                score = 0.65 * cos_ur + 0.35 * novelty
    elif u_set:
        # No explicit team/contest target skills: score pure complementarity vs current members + role fit
        novelty = len(u_set - c_set) / len(u_set)
        score = (0.60 * novelty + 0.40 * role_fit) if t_roles else (0.50 * novelty)
    else:
        score = role_fit

    return TeamSkillMatch(
        match_score=round(min(1.0, max(0.0, score)) * 100),
        complementary_skills=[u_map[k] for k in comp_keys],
        matched_skills=[u_map[k] for k in matched_keys],
        missing_team_skills=[r_map[k] for k in missing_keys],
    )
