"""Integration tests for Competition Team Formation & Join Requests (TASK-SRV-02 — Pure OLTP ACID)."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from acdp.config import settings


async def _register_and_login(
    client: AsyncClient,
    *,
    full_name: str,
    student_id: str | None = None,
) -> tuple[str, str]:
    email = f"test_{uuid.uuid4().hex[:8]}@hcmute.edu.vn"
    password = "TeamPass123!"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": password,
            "student_or_staff_id": student_id,
        },
    )
    assert reg.status_code == 201, reg.text
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    body = login.json()
    return body["access_token"], body["user"]["id"]


async def _find_competition_keys(client: AsyncClient) -> dict[str, str]:
    resp = await client.get("/api/v1/competitions?page=1&page_size=100")
    assert resp.status_code == 200
    items = resp.json()["items"]
    solo_key = ""
    team_key = ""
    unspecified_key = ""
    for item in items:
        tmax = item.get("team_size_max")
        if tmax == 1 and not solo_key:
            solo_key = item["competition_key"]
        elif tmax is not None and tmax >= 3 and not team_key:
            team_key = item["competition_key"]
        elif tmax is None and not unspecified_key:
            unspecified_key = item["competition_key"]
    assert solo_key, "Expected at least one solo-only competition in Gold"
    assert team_key, "Expected at least one multi-member competition (>=3) in Gold"
    assert unspecified_key, "Expected at least one unspecified team_size_max competition in Gold"
    return {"solo": solo_key, "team": team_key, "unspecified": unspecified_key}


@pytest.mark.anyio
async def test_teams_gold_validation_and_solo_only_guard(api_client: AsyncClient) -> None:
    keys = await _find_competition_keys(api_client)
    token, _ = await _register_and_login(api_client, full_name="Leader Gold", student_id="23133001")
    headers = {"Authorization": f"Bearer {token}"}

    # Unknown competition_key -> 404
    missing_get = await api_client.get("/api/v1/competitions/nonexistent_key_999/teams")
    assert missing_get.status_code == 404
    missing_post = await api_client.post(
        "/api/v1/competitions/nonexistent_key_999/teams",
        json={"name": "Ghost Team"},
        headers=headers,
    )
    assert missing_post.status_code == 404

    # Solo-only contest (Code Tour 2026) -> GET flags is_solo_only, POST blocked with 400
    solo_get = await api_client.get(f"/api/v1/competitions/{keys['solo']}/teams")
    assert solo_get.status_code == 200
    assert solo_get.json()["is_solo_only"] is True
    assert solo_get.json()["effective_max_members"] == 1

    solo_post = await api_client.post(
        f"/api/v1/competitions/{keys['solo']}/teams",
        json={"name": "Solo Blocked Team"},
        headers=headers,
    )
    assert solo_post.status_code == 400

    # Multi-member contest -> exceeding Gold team_size_max is rejected (400)
    team_get = await api_client.get(f"/api/v1/competitions/{keys['team']}/teams")
    assert team_get.status_code == 200
    eff_max = team_get.json()["effective_max_members"]
    over_post = await api_client.post(
        f"/api/v1/competitions/{keys['team']}/teams",
        json={"name": "Over Cap Team", "max_members": eff_max + 1},
        headers=headers,
    )
    assert over_post.status_code == 400

    # Unspecified team_size_max -> cap=10, default=4 succeeds
    unspec_over = await api_client.post(
        f"/api/v1/competitions/{keys['unspecified']}/teams",
        json={"name": "Too Big Unspec", "max_members": 11},
        headers=headers,
    )
    assert unspec_over.status_code == 400

    unspec_ok = await api_client.post(
        f"/api/v1/competitions/{keys['unspecified']}/teams",
        json={"name": f"HCMUTE Unspec {uuid.uuid4().hex[:6]}"},
        headers=headers,
    )
    assert unspec_ok.status_code == 201
    assert unspec_ok.json()["max_members"] == 4


@pytest.mark.anyio
async def test_team_full_acid_lifecycle_privacy_and_mini_cv(api_client: AsyncClient) -> None:
    keys = await _find_competition_keys(api_client)
    comp_key = keys["team"]

    tok1, _uid1 = await _register_and_login(api_client, full_name="SV1 Leader", student_id="23133010")
    tok2, _uid2 = await _register_and_login(api_client, full_name="SV2 Applicant", student_id="23133011")
    tok3, _uid3 = await _register_and_login(api_client, full_name="SV3 Backup", student_id="23133012")
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}
    h3 = {"Authorization": f"Bearer {tok3}"}

    # Populate SV1 phone + SV2 Mini-CV
    await api_client.put(
        "/api/v1/profile/me",
        json={"phone": "0901234567", "major": "Kỹ thuật Dữ liệu", "skills": ["Python", "DuckDB"]},
        headers=h1,
    )
    await api_client.put(
        "/api/v1/profile/me",
        json={
            "student_or_staff_id": "23133011",
            "faculty": "Khoa Công nghệ Thông tin",
            "major": "Trí tuệ Nhân tạo",
            "academic_year": "K23",
            "skills": ["PyTorch", "NLP", "FastAPI"],
            "preferred_roles": ["AI / ML Engineer"],
            "bio": "Có kinh nghiệm NLP và RAG.",
        },
        headers=h2,
    )

    team_name = f"UTE Data Ninjas {uuid.uuid4().hex[:5]}"
    create_resp = await api_client.post(
        f"/api/v1/competitions/{comp_key}/teams",
        json={
            "name": team_name,
            "description": "Tìm bạn làm mô hình và pitching.",
            "looking_for_roles": ["AI / ML Engineer", "Business & Pitching"],
            "required_skills": ["Python", "PyTorch"],
            "contact_note": "Zalo nhóm: https://zalo.me/g/demo123",
            "max_members": 2,
        },
        headers=h1,
    )
    assert create_resp.status_code == 201, create_resp.text
    team = create_resp.json()
    team_id = team["id"]
    assert team["approved_count"] == 1
    assert team["slots_remaining"] == 1
    assert team["status"] == "recruiting"
    assert team["contact_note"] == "Zalo nhóm: https://zalo.me/g/demo123"

    # Duplicate team name -> 409
    dup_resp = await api_client.post(
        f"/api/v1/competitions/{comp_key}/teams",
        json={"name": team_name.lower(), "max_members": 2},
        headers=h2,
    )
    assert dup_resp.status_code == 409

    # Anonymous viewer cannot see contact_note, email, phone, or pending_requests
    anon_get = await api_client.get(f"/api/v1/teams/{team_id}")
    assert anon_get.status_code == 200
    anon_body = anon_get.json()
    assert anon_body["contact_note"] is None
    assert anon_body["pending_requests"] == []
    assert anon_body["members"][0]["email"] is None
    assert anon_body["members"][0]["phone"] is None

    # SV2 and SV3 request to join
    j2 = await api_client.post(
        f"/api/v1/teams/{team_id}/join",
        json={"desired_position": "AI / ML Engineer", "join_message": "Mình làm PyTorch rất chắc."},
        headers=h2,
    )
    assert j2.status_code == 201
    assert j2.json()["viewer_membership_status"] == "pending"
    assert j2.json()["contact_note"] is None  # Still hidden while pending

    # Duplicate pending request -> 409
    j2_dup = await api_client.post(f"/api/v1/teams/{team_id}/join", json={}, headers=h2)
    assert j2_dup.status_code == 409

    j3 = await api_client.post(
        f"/api/v1/teams/{team_id}/join",
        json={"desired_position": "Data Engineer", "join_message": "Xin slot dự bị."},
        headers=h3,
    )
    assert j3.status_code == 201

    # Leader inspects pending_requests and sees SV2's Mini-CV snapshot
    leader_view = (await api_client.get(f"/api/v1/teams/{team_id}", headers=h1)).json()
    assert leader_view["pending_count"] == 2
    sv2_req = next(r for r in leader_view["pending_requests"] if r["full_name"] == "SV2 Applicant")
    sv3_req = next(r for r in leader_view["pending_requests"] if r["full_name"] == "SV3 Backup")
    assert sv2_req["major"] == "Trí tuệ Nhân tạo"
    assert "PyTorch" in sv2_req["skills"]
    assert sv2_req["completeness_pct"] > 0

    # Leader approves SV2 -> reaches max_members=2 -> team becomes 'full'
    app2 = await api_client.patch(
        f"/api/v1/teams/{team_id}/members/{sv2_req['membership_id']}",
        json={"action": "approve"},
        headers=h1,
    )
    assert app2.status_code == 200
    assert app2.json()["approved_count"] == 2
    assert app2.json()["status"] == "full"

    # Approved SV2 now sees contact_note & member email, but NOT leader's private phone
    sv2_view = (await api_client.get(f"/api/v1/teams/{team_id}", headers=h2)).json()
    assert sv2_view["contact_note"] == "Zalo nhóm: https://zalo.me/g/demo123"
    leader_member = next(m for m in sv2_view["members"] if m["member_role"] == "leader")
    assert leader_member["email"] is not None
    assert leader_member["phone"] is None

    # Approving SV3 while full -> 409
    app3_full = await api_client.patch(
        f"/api/v1/teams/{team_id}/members/{sv3_req['membership_id']}",
        json={"action": "approve"},
        headers=h1,
    )
    assert app3_full.status_code == 409

    # SV2 leaves -> team auto-reopens to 'recruiting'
    leave2 = await api_client.post(f"/api/v1/teams/{team_id}/leave", headers=h2)
    assert leave2.status_code == 200
    assert leave2.json()["approved_count"] == 1
    assert leave2.json()["status"] == "recruiting"

    # Leader cannot leave -> 400
    leave1 = await api_client.post(f"/api/v1/teams/{team_id}/leave", headers=h1)
    assert leave1.status_code == 400

    # Leader approves SV3 -> full again, then removes SV3 -> recruiting again
    app3 = await api_client.patch(
        f"/api/v1/teams/{team_id}/members/{sv3_req['membership_id']}",
        json={"action": "approve"},
        headers=h1,
    )
    assert app3.status_code == 200
    assert app3.json()["status"] == "full"

    rem3 = await api_client.patch(
        f"/api/v1/teams/{team_id}/members/{sv3_req['membership_id']}",
        json={"action": "remove"},
        headers=h1,
    )
    assert rem3.status_code == 200
    assert rem3.json()["approved_count"] == 1
    assert rem3.json()["status"] == "recruiting"

    # Leader updates team & closes recruiting, then disbands
    patch_res = await api_client.patch(
        f"/api/v1/teams/{team_id}",
        json={"description": "Đã chốt đội hình nội bộ.", "status": "closed"},
        headers=h1,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "closed"

    del_res = await api_client.delete(f"/api/v1/teams/{team_id}", headers=h1)
    assert del_res.status_code == 204
    assert (await api_client.get(f"/api/v1/teams/{team_id}")).status_code == 404


@pytest.mark.anyio
async def test_partial_unique_index_auto_withdraw_and_concurrent_approve(api_client: AsyncClient) -> None:
    keys = await _find_competition_keys(api_client)
    comp_key = keys["team"]

    tok1, _ = await _register_and_login(api_client, full_name="Leader A", student_id="23133020")
    tok2, _ = await _register_and_login(api_client, full_name="Leader B", student_id="23133021")
    tok3, _ = await _register_and_login(api_client, full_name="Applicant 3", student_id="23133022")
    tok4, _ = await _register_and_login(api_client, full_name="Applicant 4", student_id="23133023")
    tok5, _ = await _register_and_login(api_client, full_name="Applicant 5", student_id="23133024")

    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}
    h3 = {"Authorization": f"Bearer {tok3}"}
    h4 = {"Authorization": f"Bearer {tok4}"}
    h5 = {"Authorization": f"Bearer {tok5}"}

    team_a = (
        await api_client.post(
            f"/api/v1/competitions/{comp_key}/teams",
            json={"name": f"Team Alpha {uuid.uuid4().hex[:5]}", "max_members": 2},
            headers=h1,
        )
    ).json()
    team_b = (
        await api_client.post(
            f"/api/v1/competitions/{comp_key}/teams",
            json={"name": f"Team Beta {uuid.uuid4().hex[:5]}", "max_members": 2},
            headers=h2,
        )
    ).json()

    # Applicant 3 applies to BOTH Team A and Team B
    req_a = await api_client.post(f"/api/v1/teams/{team_a['id']}/join", json={}, headers=h3)
    req_b = await api_client.post(f"/api/v1/teams/{team_b['id']}/join", json={}, headers=h3)
    assert req_a.status_code == 201
    assert req_b.status_code == 201
    mid_3_in_a = req_a.json()["viewer_membership_id"]

    # Team A approves Applicant 3 -> pending request in Team B must auto-withdraw
    approve_a = await api_client.patch(
        f"/api/v1/teams/{team_a['id']}/members/{mid_3_in_a}",
        json={"action": "approve"},
        headers=h1,
    )
    assert approve_a.status_code == 200
    team_b_after = (await api_client.get(f"/api/v1/teams/{team_b['id']}", headers=h2)).json()
    assert team_b_after["pending_count"] == 0

    # Applicant 3 cannot create Team C or join Team B on the same competition
    assert (
        await api_client.post(
            f"/api/v1/competitions/{comp_key}/teams",
            json={"name": "Team Charlie"},
            headers=h3,
        )
    ).status_code == 409
    assert (await api_client.post(f"/api/v1/teams/{team_b['id']}/join", json={}, headers=h3)).status_code == 409

    # Concurrency race test: Team B (max_members=2, 1 slot left) receives requests from SV4 and SV5
    r4 = await api_client.post(f"/api/v1/teams/{team_b['id']}/join", json={}, headers=h4)
    r5 = await api_client.post(f"/api/v1/teams/{team_b['id']}/join", json={}, headers=h5)
    assert r4.status_code == 201 and r5.status_code == 201
    mid4 = r4.json()["viewer_membership_id"]
    mid5 = r5.json()["viewer_membership_id"]

    res4, res5 = await asyncio.gather(
        api_client.patch(
            f"/api/v1/teams/{team_b['id']}/members/{mid4}",
            json={"action": "approve"},
            headers=h2,
        ),
        api_client.patch(
            f"/api/v1/teams/{team_b['id']}/members/{mid5}",
            json={"action": "approve"},
            headers=h2,
        ),
    )
    assert sorted([res4.status_code, res5.status_code]) == [200, 409]
    final_b = (await api_client.get(f"/api/v1/teams/{team_b['id']}", headers=h2)).json()
    assert final_b["approved_count"] == 2
    assert final_b["status"] == "full"


@pytest.mark.anyio
async def test_teams_rbac_and_my_teams_summary(api_client: AsyncClient) -> None:
    keys = await _find_competition_keys(api_client)
    comp_key = keys["team"]

    tok1, _ = await _register_and_login(api_client, full_name="Owner SV1", student_id="23133030")
    tok2, _ = await _register_and_login(api_client, full_name="Outsider SV2", student_id="23133031")
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    team = (
        await api_client.post(
            f"/api/v1/competitions/{comp_key}/teams",
            json={"name": f"RBAC Team {uuid.uuid4().hex[:5]}", "max_members": 3},
            headers=h1,
        )
    ).json()
    team_id = team["id"]

    join2 = await api_client.post(f"/api/v1/teams/{team_id}/join", json={}, headers=h2)
    assert join2.status_code == 201
    mid2 = join2.json()["viewer_membership_id"]

    # Non-leader forbidden on PATCH team, DELETE team, and PATCH member
    assert (await api_client.patch(f"/api/v1/teams/{team_id}", json={"name": "Hijack"}, headers=h2)).status_code == 403
    assert (await api_client.delete(f"/api/v1/teams/{team_id}", headers=h2)).status_code == 403
    assert (
        await api_client.patch(
            f"/api/v1/teams/{team_id}/members/{mid2}",
            json={"action": "approve"},
            headers=h2,
        )
    ).status_code == 403

    # GET /api/v1/teams/my returns accurate summaries for both leader and pending applicant
    my1 = await api_client.get("/api/v1/teams/my", headers=h1)
    assert my1.status_code == 200
    assert any(t["team_id"] == team_id and t["my_role"] == "leader" and t["pending_count"] == 1 for t in my1.json())

    my2 = await api_client.get("/api/v1/teams/my", headers=h2)
    assert my2.status_code == 200
    assert any(t["team_id"] == team_id and t["my_status"] == "pending" for t in my2.json())


@pytest.mark.anyio
async def test_team_summary_endpoint_gold_enrichment_and_privacy(api_client: AsyncClient) -> None:
    keys = await _find_competition_keys(api_client)
    comp_key = keys["team"]

    tok_leader, uid_leader = await _register_and_login(
        api_client, full_name="SV1 Summary Leader", student_id="23133040"
    )
    tok_member, _uid_member = await _register_and_login(
        api_client, full_name="SV2 Summary Member", student_id="23133041"
    )
    tok_pending, _uid_pending = await _register_and_login(
        api_client, full_name="SV3 Summary Pending", student_id="23133042"
    )
    tok_lecturer, uid_lecturer = await _register_and_login(
        api_client, full_name="GV1 Advisor", student_id="GV001"
    )

    # Promote GV1 to lecturer directly in OLTP DB for role-based privacy verification
    eng = create_async_engine(
        settings.get_database_url(),
        poolclass=NullPool,
        connect_args=settings.get_asyncpg_connect_args(),
    )
    try:
        async with eng.begin() as conn:
            await conn.execute(
                text("UPDATE users SET role = 'lecturer' WHERE id = :uid"),
                {"uid": uid_lecturer},
            )
    finally:
        await eng.dispose()

    h_leader = {"Authorization": f"Bearer {tok_leader}"}
    h_member = {"Authorization": f"Bearer {tok_member}"}
    h_pending = {"Authorization": f"Bearer {tok_pending}"}
    h_lecturer = {"Authorization": f"Bearer {tok_lecturer}"}

    await api_client.put(
        "/api/v1/profile/me",
        json={
            "faculty": "Khoa Công nghệ Thông tin",
            "major": "Kỹ thuật Dữ liệu",
            "academic_year": "K23",
            "phone": "0909000111",
            "bio": "Trưởng nhóm phụ trách kiến trúc dữ liệu.",
            "achievements_summary": "Giải Nhì NCKH Sinh viên 2025",
            "skills": ["Python", "DuckDB", "FastAPI"],
            "github_url": "https://github.com/example-leader",
            "linkedin_url": "https://linkedin.com/in/example-leader",
        },
        headers=h_leader,
    )
    await api_client.put(
        "/api/v1/profile/me",
        json={
            "faculty": "Khoa Công nghệ Thông tin",
            "major": "Trí tuệ Nhân tạo",
            "academic_year": "K23",
            "phone": "0909000222",
            "bio": "Chuyên sâu NLP và đánh giá mô hình.",
            "achievements_summary": "Top 5 AI Challenge 2025",
            "skills": ["PyTorch", "NLP"],
            "cv_url": "https://example.com/sv2-cv",
            "linkedin_url": "https://linkedin.com/in/example-member",
        },
        headers=h_member,
    )

    team = (
        await api_client.post(
            f"/api/v1/competitions/{comp_key}/teams",
            json={
                "name": f"Summary Team {uuid.uuid4().hex[:6]}",
                "description": "Đội thi nghiên cứu giải pháp cho vòng chung kết.",
                "contact_note": "Zalo nhóm: https://zalo.me/g/summary-demo",
                "max_members": 3,
            },
            headers=h_leader,
        )
    ).json()
    team_id = team["id"]

    j2 = (
        await api_client.post(
            f"/api/v1/teams/{team_id}/join",
            json={"desired_position": "AI / ML Engineer"},
            headers=h_member,
        )
    ).json()
    await api_client.patch(
        f"/api/v1/teams/{team_id}/members/{j2['viewer_membership_id']}",
        json={"action": "approve"},
        headers=h_leader,
    )
    # Pending applicant should NOT appear in approved members list of summary
    await api_client.post(
        f"/api/v1/teams/{team_id}/join",
        json={"desired_position": "Frontend"},
        headers=h_pending,
    )

    # 1. Anonymous viewer: gets competition + Mini-CV bio/achievements/linkedin, NO email/phone/contact_note/pending
    anon_resp = await api_client.get(f"/api/v1/teams/{team_id}/summary")
    assert anon_resp.status_code == 200, anon_resp.text
    anon = anon_resp.json()
    assert anon["is_competition_archived"] is False
    assert anon["competition"]["competition_key"] == comp_key
    assert anon["competition"]["canonical_url"].startswith("http")
    assert anon["team"]["approved_count"] == 2
    assert anon["team"]["contact_note"] is None
    assert anon["team"]["pending_requests"] == []
    assert [m["full_name"] for m in anon["team"]["members"]] == [
        "SV1 Summary Leader",
        "SV2 Summary Member",
    ]
    leader_anon = anon["team"]["members"][0]
    assert leader_anon["bio"] == "Trưởng nhóm phụ trách kiến trúc dữ liệu."
    assert leader_anon["achievements_summary"] == "Giải Nhì NCKH Sinh viên 2025"
    assert leader_anon["linkedin_url"] == "https://linkedin.com/in/example-leader"
    assert leader_anon["email"] is None
    assert leader_anon["phone"] is None

    # 2. Approved member: sees contact_note and teammates' email, but NOT leader's private phone
    mem_resp = await api_client.get(f"/api/v1/teams/{team_id}/summary", headers=h_member)
    assert mem_resp.status_code == 200
    mem = mem_resp.json()
    assert mem["team"]["contact_note"] == "Zalo nhóm: https://zalo.me/g/summary-demo"
    assert mem["team"]["pending_requests"] == []
    assert mem["team"]["members"][0]["email"] is not None
    assert mem["team"]["members"][0]["phone"] is None
    assert mem["team"]["members"][1]["phone"] == "0909000222"

    # 3. Lecturer: sees contact_note + ALL members' email AND phone for advisor verification
    lec_resp = await api_client.get(f"/api/v1/teams/{team_id}/summary", headers=h_lecturer)
    assert lec_resp.status_code == 200
    lec = lec_resp.json()
    assert lec["team"]["contact_note"] == "Zalo nhóm: https://zalo.me/g/summary-demo"
    assert lec["team"]["members"][0]["email"] is not None
    assert lec["team"]["members"][0]["phone"] == "0909000111"
    assert lec["team"]["members"][1]["phone"] == "0909000222"
    assert lec["team"]["members"][1]["cv_url"] == "https://example.com/sv2-cv"

    # 4. Error handling: 404 nonexistent UUID, 422 malformed UUID
    missing_resp = await api_client.get(f"/api/v1/teams/{uuid.uuid4()}/summary")
    assert missing_resp.status_code == 404
    bad_resp = await api_client.get("/api/v1/teams/not-a-uuid/summary")
    assert bad_resp.status_code == 422

    # Verify leader_id unused warning free
    assert uid_leader


@pytest.mark.anyio
async def test_team_skill_vector_complementarity_ranking(api_client: AsyncClient) -> None:
    """Verify student covering a team's missing gap skills ranks above a team with duplicated skills."""
    keys = await _find_competition_keys(api_client)
    comp_key = keys["team"]

    tok_l1, _ = await _register_and_login(api_client, full_name="Leader Gap", student_id="23133101")
    tok_l2, _ = await _register_and_login(api_client, full_name="Leader Full", student_id="23133102")
    tok_v, _ = await _register_and_login(api_client, full_name="Viewer PyTorch", student_id="23133103")
    hl1 = {"Authorization": f"Bearer {tok_l1}"}
    hl2 = {"Authorization": f"Bearer {tok_l2}"}
    hv = {"Authorization": f"Bearer {tok_v}"}

    await api_client.put(
        "/api/v1/profile/me",
        json={"skills": ["Python", "SQL"], "preferred_roles": ["Data Engineer"]},
        headers=hl1,
    )
    await api_client.put(
        "/api/v1/profile/me",
        json={"skills": ["PyTorch", "Docker"], "preferred_roles": ["AI / ML Engineer"]},
        headers=hl2,
    )
    await api_client.put(
        "/api/v1/profile/me",
        json={"skills": ["PyTorch", "Docker"], "preferred_roles": ["AI / ML Engineer"]},
        headers=hv,
    )

    tag = uuid.uuid4().hex[:6]
    gap_team_res = await api_client.post(
        f"/api/v1/competitions/{comp_key}/teams",
        json={
            "name": f"Gap Team {tag}",
            "looking_for_roles": ["AI / ML Engineer"],
            "required_skills": ["Python", "PyTorch", "Docker"],
            "max_members": 3,
        },
        headers=hl1,
    )
    assert gap_team_res.status_code == 201

    dup_team_res = await api_client.post(
        f"/api/v1/competitions/{comp_key}/teams",
        json={
            "name": f"Dup Team {tag}",
            "looking_for_roles": ["Business & Pitching"],
            "required_skills": ["PyTorch", "Docker"],
            "max_members": 3,
        },
        headers=hl2,
    )
    assert dup_team_res.status_code == 201

    listed = await api_client.get(f"/api/v1/competitions/{comp_key}/teams", headers=hv)
    assert listed.status_code == 200
    teams = [t for t in listed.json()["teams"] if tag in t["name"]]
    assert len(teams) == 2
    assert teams[0]["name"] == f"Gap Team {tag}"
    assert teams[0]["skill_match_score"] > teams[1]["skill_match_score"]
    assert set(teams[0]["complementary_skills"]) == {"PyTorch", "Docker"}
    assert teams[1]["complementary_skills"] == []
