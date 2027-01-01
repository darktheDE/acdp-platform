"""Unit tests for Skill-Vector Complementarity Team Matching (WS3)."""

from __future__ import annotations

from acdp.api.services.team_matching import compute_team_skill_match


def test_skill_vector_matching_rewards_uncovered_gap_and_aliases() -> None:
    # Team needs Python, ML, Docker; Leader already has Python. Gap = {ML, Docker}.
    gap_student = compute_team_skill_match(
        viewer_skills=["Machine Learning", "Docker"],
        viewer_roles=["AI / ML Engineer"],
        team_required_skills=["Python", "ML", "Docker"],
        team_looking_roles=["AI / ML Engineer"],
        existing_member_skills=["Python"],
    )
    dup_student = compute_team_skill_match(
        viewer_skills=["Python"],
        viewer_roles=["Data Engineer"],
        team_required_skills=["Python", "ML", "Docker"],
        team_looking_roles=["AI / ML Engineer"],
        existing_member_skills=["Python"],
    )
    assert gap_student.match_score is not None
    assert dup_student.match_score is not None
    assert gap_student.match_score > dup_student.match_score
    assert gap_student.complementary_skills == ["Docker", "Machine Learning"]
    assert gap_student.matched_skills == ["Docker", "Machine Learning"]
    assert gap_student.missing_team_skills == ["Docker", "ML"]
    assert dup_student.complementary_skills == []


def test_skill_vector_matching_returns_none_for_empty_profile() -> None:
    res = compute_team_skill_match(
        viewer_skills=[],
        viewer_roles=[],
        team_required_skills=["Python"],
        team_looking_roles=["Backend"],
        existing_member_skills=[],
    )
    assert res.match_score is None
    assert res.complementary_skills == []
