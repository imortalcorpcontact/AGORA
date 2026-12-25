# ruff: noqa: I001
import base64
from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID


from io import BytesIO

from PIL import Image


def valid_png() -> bytes:
    output = BytesIO()
    Image.new("RGB", (2, 2), "red").save(output, format="PNG")
    return output.getvalue()


from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from agora_api import account_security
from agora_api.database import get_db
from agora_api.main import app
from agora_api.models import Attachment, Base, DirectConversation, DirectMessage, MembershipSnapshot, PlatformRole, Server, ServerMember, User, UserBadge, UserProfile
from agora_api.features import ClassEnrollment, Classroom
from agora_api.settings import settings


@pytest.fixture()
def test_client(tmp_path, monkeypatch) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    # Never send real emails from automated tests, even when the developer .env has SMTP configured.
    monkeypatch.setattr(account_security, "_send_email", lambda recipient, subject, body: None)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr(settings, "report_evidence_dir", tmp_path / "evidence")
    monkeypatch.setattr(settings, "school_card_dir", tmp_path / "school-cards")
    monkeypatch.setattr(settings, "attachment_dir", tmp_path / "attachments")
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def create_account(client: TestClient, factory: sessionmaker[Session], email: str, handle: str, verified: bool = True) -> str:
    response = client.post("/api/v1/auth/register", json={
        "email": email,
        "username": handle,
        "handle": handle,
        "account_type": "student",
        "password": "Strong-Test-Password-123",
    })
    assert response.status_code == 201
    user_id = response.json()["id"]
    with factory() as db:
        user = db.get(User, user_id)
        assert user is not None
        user.email_verified_at = datetime.now(UTC)
        if verified:
            user.verification_status = "verified"
            classroom = db.scalar(select(Classroom).where(
                Classroom.establishment == "Établissement de test",
                Classroom.school_year == "2026-2027",
                Classroom.grade == "Terminale",
                Classroom.section == 1,
            ))
            if classroom is None:
                classroom = Classroom(
                    establishment="Établissement de test",
                    school_year="2026-2027",
                    grade="Terminale",
                    section=1,
                )
                db.add(classroom)
                db.flush()
            user.school_establishment = classroom.establishment
            db.add(ClassEnrollment(
                classroom_id=classroom.id,
                user_id=user.id,
                school_year=classroom.school_year,
            ))
        db.commit()
    login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "Strong-Test-Password-123",
    })
    assert login.status_code == 200
    return login.json()["access_token"]


def test_teacher_registration_is_pending_and_school_card_rejects_non_images(test_client) -> None:
    client, factory = test_client
    teacher = client.post("/api/v1/auth/register", json={
        "email": "teacher@example.test",
        "username": "teacher_user",
        "handle": "teacher_user",
        "account_type": "teacher",
        "requested_role": "teacher",
        "password": "Strong-Test-Password-123",
    })
    assert teacher.status_code == 201
    assert teacher.json()["verification_status"] == "pending"
    login = client.post("/api/v1/auth/login", json={
        "email": "teacher@example.test", "password": "Strong-Test-Password-123",
    })
    assert login.status_code == 200
    with factory() as db:
        user = db.scalar(select(User).where(User.email == "teacher@example.test"))
        assert user is not None
        user.email_verified_at = datetime.now(UTC)
        db.commit()
    admin_token = create_account(client, factory, "staffverifyadmin@example.test", "staff_verify_admin")
    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "staffverifyadmin@example.test"))
        assert admin is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        db.commit()
    approved = client.post(
        f"/api/v1/auth/verification/{teacher.json()['id']}?status=verified",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approved.status_code == 200
    assert "teacher" in client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"}
    ).json()["platform_roles"]

    token = create_account(client, factory, "cardtest@example.test", "card_test", verified=False)
    headers = {"Authorization": f"Bearer {token}"}
    invalid_image = client.post(
        "/api/v1/auth/school-card",
        headers=headers,
        files={"file": ("not-an-image.png", b"not an image", "image/png")},
    )
    assert invalid_image.status_code == 415


def test_pending_user_can_only_use_support(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "pending@example.test", "pending_user", verified=False)
    headers = {"Authorization": f"Bearer {token}"}

    card_upload = client.post(
        "/api/v1/auth/school-card",
        headers=headers,
        files={"file": ("carte.png", valid_png(), "image/png")},
    )
    assert card_upload.status_code == 201
    assert client.get("/api/v1/servers", headers=headers).status_code == 403
    sent = client.post("/api/v1/support/messages", headers=headers, json={"body": "Bonjour, je souhaite faire vérifier mon compte."})
    assert sent.status_code == 201
    history = client.get("/api/v1/support/messages", headers=headers)
    assert history.status_code == 200
    assert history.json()[0]["body"].startswith("Bonjour")

    staff_token = create_account(client, factory, "supportstaff@example.test", "support_staff")
    with factory() as db:
        staff = db.scalar(select(User).where(User.email == "supportstaff@example.test"))
        pending_user = db.scalar(select(User).where(User.email == "pending@example.test"))
        assert staff is not None and pending_user is not None
        db.add(PlatformRole(user_id=staff.id, role="moderator"))
        staff.verification_status = "pending"
        db.commit()
        pending_id = str(pending_user.id)
    staff_headers = {"Authorization": f"Bearer {staff_token}"}
    assert client.get("/api/v1/support/conversations", headers=staff_headers).status_code == 403
    with factory() as db:
        staff = db.scalar(select(User).where(User.email == "supportstaff@example.test"))
        assert staff is not None
        staff.verification_status = "verified"
        db.commit()
    inbox = client.get("/api/v1/support/conversations", headers=staff_headers)
    assert inbox.status_code == 200
    reply = client.post("/api/v1/support/messages", headers=staff_headers, json={
        "conversation_user_id": pending_id, "body": "Nous allons examiner ta demande.",
    })
    assert reply.status_code == 201
    history = client.get("/api/v1/support/messages", headers=headers)
    assert len(history.json()) == 2

    admin_token = create_account(client, factory, "verifyadmin@example.test", "verify_admin")
    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "verifyadmin@example.test"))
        pending_user = db.scalar(select(User).where(User.email == "pending@example.test"))
        assert admin is not None and pending_user is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        classroom = db.scalar(select(Classroom).where(
            Classroom.establishment == "Établissement de test",
            Classroom.school_year == "2026-2027",
            Classroom.grade == "Terminale",
            Classroom.section == 1,
        ))
        assert classroom is not None
        db.add(ClassEnrollment(
            classroom_id=classroom.id,
            user_id=pending_user.id,
            school_year=classroom.school_year,
        ))
        pending_id = str(pending_user.id)
        db.commit()
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    pending_queue = client.get("/api/v1/admin/users/pending", headers=admin_headers)
    assert pending_queue.status_code == 200
    pending_item = next(item for item in pending_queue.json() if item["id"] == pending_id)
    assert pending_item["school_card_uploaded"] is True
    assert client.get(
        f"/api/v1/admin/users/{pending_id}/school-card",
        headers=staff_headers,
    ).status_code == 403
    card_preview = client.get(
        f"/api/v1/admin/users/{pending_id}/school-card",
        headers=admin_headers,
    )
    assert card_preview.status_code == 200
    assert card_preview.headers["cache-control"] == "private, no-store"
    verified = client.post(f"/api/v1/auth/verification/{pending_id}?status=verified", headers=admin_headers)
    assert verified.status_code == 200
    assert verified.json()["school_card_deleted"] is True
    assert client.get(
        f"/api/v1/admin/users/{pending_id}/school-card",
        headers=admin_headers,
    ).status_code == 404
    assert client.get("/api/v1/servers", headers=headers).status_code == 200


def test_report_requires_screenshot_and_admin_sanction_is_enforced(test_client) -> None:
    client, factory = test_client
    owner_token = create_account(client, factory, "owner@example.test", "owner_user")
    reporter_token = create_account(client, factory, "reporter@example.test", "reporter_user")
    admin_token = create_account(client, factory, "admin@example.test", "admin_user")
    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "admin@example.test"))
        assert admin is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        db.commit()

    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    reporter_headers = {"Authorization": f"Bearer {reporter_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    created_server = client.post("/api/v1/servers", headers=owner_headers, json={
        "name": "Serveur de test", "description": "Test", "visibility": "public",
    })
    assert created_server.status_code == 201
    server_id = created_server.json()["id"]
    assert client.post(f"/api/v1/servers/{server_id}/join", headers=reporter_headers).status_code == 200

    sent_message = client.post(f"/api/v1/servers/{server_id}/messages", headers=owner_headers, json={"content": "Message à signaler"})
    assert sent_message.status_code == 201
    message_id = sent_message.json()["id"]

    no_capture = client.post("/api/v1/reports", headers=reporter_headers, data={
        "message_id": message_id, "reason": "harassment",
    })
    assert no_capture.status_code == 422

    report = client.post("/api/v1/reports", headers=reporter_headers, data={
        "message_id": message_id, "reason": "harassment", "description": "Message problématique.",
    }, files={"screenshot": ("capture.png", valid_png(), "image/png")})
    assert report.status_code == 201
    queue = client.get("/api/v1/moderation/reports", headers=admin_headers)
    assert queue.status_code == 200
    report_id = report.json()["id"]

    decision = client.post(f"/api/v1/moderation/reports/{report_id}/decision", headers=admin_headers, data={
        "decision": "temporary_ban", "reason": "Violation confirmée après examen.", "duration_hours": "1",
    })
    assert decision.status_code == 200
    # The existing session is revoked immediately; a fresh login is still allowed
    # so the member can submit an appeal, but protected community routes remain blocked.
    assert client.get("/api/v1/servers", headers=owner_headers).status_code == 401
    fresh_login = client.post("/api/v1/auth/login", json={
        "email": "owner@example.test", "password": "Strong-Test-Password-123",
    })
    assert fresh_login.status_code == 200
    fresh_headers = {"Authorization": f"Bearer {fresh_login.json()['access_token']}"}
    assert client.get("/api/v1/servers", headers=fresh_headers).status_code == 403
    with factory() as db:
        owner = db.scalar(select(User).where(User.email == "owner@example.test"))
        assert owner is not None
        assert db.scalar(select(ServerMember.user_id).where(ServerMember.user_id == owner.id)) is None
        assert db.scalar(select(MembershipSnapshot.id).where(MembershipSnapshot.user_id == owner.id)) is not None


def test_suggestions_votes_and_request_to_join(test_client) -> None:
    client, factory = test_client
    owner_token = create_account(client, factory, "joinowner@example.test", "join_owner")
    member_token = create_account(client, factory, "joinmember@example.test", "join_member")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    member_headers = {"Authorization": f"Bearer {member_token}"}

    suggestion = client.post("/api/v1/suggestions", headers=member_headers, json={
        "title": "Ajouter une matière", "category": "subject",
        "description": "Ajouter une catégorie de matière à l'annuaire.",
    })
    assert suggestion.status_code == 201
    suggestion_id = suggestion.json()["id"]
    vote = client.post(f"/api/v1/suggestions/{suggestion_id}/vote", headers=member_headers)
    assert vote.status_code == 200
    assert vote.json()["votes"] == 1

    server = client.post("/api/v1/servers", headers=owner_headers, json={
        "name": "Serveur sur demande", "description": "", "visibility": "request",
    })
    server_id = server.json()["id"]
    join = client.post(f"/api/v1/servers/{server_id}/join", headers=member_headers)
    assert join.status_code == 200
    assert join.json()["request_pending"] is True
    requests = client.get(f"/api/v1/servers/{server_id}/join-requests", headers=owner_headers)
    assert requests.status_code == 200
    request_id = requests.json()[0]["id"]
    approved = client.post(
        f"/api/v1/servers/{server_id}/join-requests/{request_id}?decision=approve",
        headers=owner_headers,
    )
    assert approved.status_code == 200
    assert client.get(f"/api/v1/servers/{server_id}/messages", headers=member_headers).status_code == 200



def test_first_founder_bootstrap_initializes_only_one_verified_account(test_client, monkeypatch) -> None:
    client, factory = test_client
    token = create_account(client, factory, "firstonly@example.test", "first_only")
    monkeypatch.setattr(settings, "setup_secret", "test-only-founder-bootstrap-secret-123456")
    initialized = client.post(
        "/api/v1/setup/first-founder",
        headers={"X-Setup-Secret": "test-only-founder-bootstrap-secret-123456"},
        json={"email": "firstonly@example.test"},
    )
    assert initialized.status_code == 201
    assert initialized.json()["founders_created"] == 1
    profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["platform_roles"] == ["founder"]
    assert profile.json()["verification_status"] == "verified"
    with factory() as db:
        assert db.scalar(select(PlatformRole).where(PlatformRole.role == "founder")) is not None
    duplicate = client.post(
        "/api/v1/setup/first-founder",
        headers={"X-Setup-Secret": "test-only-founder-bootstrap-secret-123456"},
        json={"email": "firstonly@example.test"},
    )
    assert duplicate.status_code == 409


def test_founder_bootstrap_creates_exactly_two_protected_founders(test_client, monkeypatch) -> None:
    client, factory = test_client
    first_token = create_account(client, factory, "founder1@example.test", "founder_one", verified=False)
    second_token = create_account(client, factory, "founder2@example.test", "founder_two", verified=False)
    monkeypatch.setattr(settings, "setup_secret", "test-only-founder-bootstrap-secret-123456")
    initialized = client.post(
        "/api/v1/setup/founders",
        headers={"X-Setup-Secret": "test-only-founder-bootstrap-secret-123456"},
        json={
            "first_founder_email": "founder1@example.test",
            "second_founder_email": "founder2@example.test",
        },
    )
    assert initialized.status_code == 201
    assert initialized.json()["founders_created"] == 2

    first_profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {first_token}"})
    second_profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {second_token}"})
    assert first_profile.json()["verification_status"] == "verified"
    assert second_profile.json()["verification_status"] == "verified"
    assert first_profile.json()["platform_roles"] == ["founder"]
    assert second_profile.json()["platform_roles"] == ["founder"]

    teacher_token = create_account(client, factory, "teacher-role@example.test", "teacher_role")
    assigned_teacher = client.post(
        "/api/v1/admin/roles",
        headers={"Authorization": f"Bearer {first_token}"},
        json={"user_id": client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {teacher_token}"}).json()["id"], "role": "teacher"},
    )
    assert assigned_teacher.status_code == 201
    teacher_profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {teacher_token}"})
    assert "teacher" in teacher_profile.json()["platform_roles"]
    removed_teacher = client.delete(
        f"/api/v1/admin/roles/{assigned_teacher.json()['user_id']}/teacher",
        headers={"Authorization": f"Bearer {first_token}"},
    )
    assert removed_teacher.status_code == 200
    assert "teacher" not in client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {teacher_token}"}).json()["platform_roles"]

    with factory() as db:
        second = db.scalar(select(User).where(User.email == "founder2@example.test"))
        assert second is not None
        second_id = str(second.id)
    protected = client.delete(
        f"/api/v1/admin/roles/{second_id}/founder",
        headers={"Authorization": f"Bearer {first_token}"},
    )
    assert protected.status_code == 403
    duplicate_setup = client.post(
        "/api/v1/setup/founders",
        headers={"X-Setup-Secret": "test-only-founder-bootstrap-secret-123456"},
        json={
            "first_founder_email": "founder1@example.test",
            "second_founder_email": "founder2@example.test",
        },
    )
    assert duplicate_setup.status_code == 409



def test_profiles_friends_dms_permissions_invites_uploads_and_voice(test_client) -> None:
    client, factory = test_client
    owner_token = create_account(client, factory, "socialowner@example.test", "social_owner")
    friend_token = create_account(client, factory, "socialfriend@example.test", "social_friend")
    guest_token = create_account(client, factory, "socialguest@example.test", "social_guest")
    owner = {"Authorization": f"Bearer {owner_token}"}
    friend = {"Authorization": f"Bearer {friend_token}"}
    guest = {"Authorization": f"Bearer {guest_token}"}

    profile = client.put("/api/v1/profiles/me", headers=owner, json={
        "username": "Owner Display", "bio": "A test bio", "status": "away",
        "theme": "dark", "pronouns": "iel",
    })
    assert profile.status_code == 200
    owner_profile = client.get("/api/v1/profiles/social_owner", headers=friend).json()
    assert owner_profile["bio"] == "A test bio"
    avatar = client.post("/api/v1/profiles/me/assets?kind=avatar", headers=owner,
        files={"file": ("avatar.png", valid_png(), "image/png")})
    assert avatar.status_code == 201
    avatar_url = client.get("/api/v1/profiles/social_owner", headers=friend).json()["avatar_url"]
    assert client.get(avatar_url, headers=friend).status_code == 200

    sent = client.post("/api/v1/friends/requests", headers=owner, json={"handle": "social_friend"})
    assert sent.status_code == 201
    incoming = client.get("/api/v1/friends/requests", headers=friend).json()
    assert len(incoming) == 1
    accepted = client.post(f"/api/v1/friends/requests/{incoming[0]['id']}/accept", headers=friend)
    assert accepted.status_code == 200
    assert len(client.get("/api/v1/friends", headers=owner).json()) == 1
    notifications = client.get("/api/v1/notifications", headers=owner).json()
    accepted_notice = next(item for item in notifications if item["kind"] == "friend_accepted")
    assert client.post(f"/api/v1/notifications/{accepted_notice['id']}/read", headers=owner).status_code == 200

    friend_id = client.get("/api/v1/auth/me", headers=friend).json()["id"]
    dm = client.post(f"/api/v1/dm/{friend_id}/messages", headers=owner, json={"content": "Salut en privé"})
    assert dm.status_code == 201
    dm_file = client.post("/api/v1/files", headers=owner, files={
        "file": ("note.txt", b"Fichier prive", "text/plain"),
    }, params={"direct_message_id": dm.json()["id"]})
    assert dm_file.status_code == 201
    owner_id = client.get("/api/v1/auth/me", headers=owner).json()["id"]
    dm_history = client.get(f"/api/v1/dm/{owner_id}/messages", headers=friend).json()
    assert dm_history[0]["content"] == "Salut en privé"
    assert dm_history[0]["attachments"][0]["filename"] == "note.txt"
    assert client.get(dm_file.json()["url"], headers=friend).status_code == 200
    orphan_upload = client.post("/api/v1/files", headers=owner, files={
        "file": ("orphan.txt", b"Sans destination", "text/plain"),
    })
    assert orphan_upload.status_code == 422

    server = client.post("/api/v1/servers", headers=owner, json={
        "name": "Serveur permissions", "description": "", "visibility": "public",
    }).json()
    server_id = server["id"]
    assert client.post(f"/api/v1/servers/{server_id}/join", headers=friend).status_code == 200
    with factory() as db:
        friend_user = db.scalar(select(User).where(User.handle == "social_friend"))
        assert friend_user is not None
        db.add(PlatformRole(user_id=friend_user.id, role="moderator"))
        db.commit()
    member_list = client.get(f"/api/v1/servers/{server_id}/members", headers=owner)
    assert member_list.status_code == 200
    friend_member = next(item for item in member_list.json() if item["handle"] == "social_friend")
    assert friend_member["role_badges"] == ["moderator", "student"]
    denied = client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "send_messages", "allowed": False,
    })
    assert denied.status_code == 200
    assert client.post(f"/api/v1/servers/{server_id}/messages", headers=friend, json={"content": "bloqué"}).status_code == 403
    client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "send_messages", "allowed": True,
    })
    server_message = client.post(f"/api/v1/servers/{server_id}/messages", headers=friend, json={"content": "autorisé"})
    assert server_message.status_code == 201
    before_channel_notices = sum(
        item["kind"] == "server_message"
        for item in client.get("/api/v1/notifications", headers=owner).json()
    )
    channels = client.get(f"/api/v1/servers/{server_id}/channels", headers=friend).json()
    text_channel = next(item for item in channels if item["type"] == "text")
    channel_message = client.post(
        f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/messages",
        headers=friend, json={"content": "Message dans un salon"},
    )
    assert channel_message.status_code == 201
    after_channel_notices = sum(
        item["kind"] == "server_message"
        for item in client.get("/api/v1/notifications", headers=owner).json()
    )
    assert after_channel_notices == before_channel_notices + 1
    server_file = client.post("/api/v1/files", headers=friend, params={"server_id": server_id, "message_id": server_message.json()["id"]},
        files={"file": ("server-note.txt", b"Document partage", "text/plain")})
    assert server_file.status_code == 201
    assert client.get(f"/api/v1/servers/{server_id}/messages", headers=owner).json()[0]["attachments"][0]["filename"] == "server-note.txt"
    hidden = client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "view_channels", "allowed": False,
    })
    assert hidden.status_code == 200
    assert client.get(f"/api/v1/servers/{server_id}/channels", headers=friend).status_code == 403
    assert client.get(f"/api/v1/servers/{server_id}/messages", headers=friend).status_code == 403
    assert client.get(server_file.json()["url"], headers=friend).status_code == 403
    client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "view_channels", "allowed": True,
    })
    unreadable = client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "read_messages", "allowed": False,
    })
    assert unreadable.status_code == 200
    assert client.get(f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/messages", headers=friend).status_code == 403
    assert client.get(server_file.json()["url"], headers=friend).status_code == 403
    client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "read_messages", "allowed": True,
    })
    member_id = client.get("/api/v1/auth/me", headers=friend).json()["id"]
    assigned = client.put(f"/api/v1/servers/{server_id}/members/{member_id}/role?role=moderator", headers=owner)
    assert assigned.status_code == 200 and assigned.json()["role"] == "moderator"

    # Custom role permissions must affect real API actions, not only be stored in the UI.
    created_role = client.post(f"/api/v1/servers/{server_id}/roles", headers=owner, json={
        "name": "Rédacteur", "color": "#6688cc", "position": 1,
        "permissions": ["view_channels", "read_history", "send_messages", "attach_files"],
        "mentionable": True, "hoist": False,
    })
    assert created_role.status_code == 201
    role_id = created_role.json()["id"]
    assigned_custom = client.put(
        f"/api/v1/servers/{server_id}/members/{member_id}/roles",
        headers=owner, json={"role_ids": [role_id]},
    )
    assert assigned_custom.status_code == 200

    # Even a role manager must not delegate the full administrator bypass.
    manager_role = client.post(f"/api/v1/servers/{server_id}/roles", headers=owner, json={
        "name": "Gestionnaire", "color": "#aa8844", "position": 2,
        "permissions": ["manage_roles"], "mentionable": False, "hoist": False,
    })
    assert manager_role.status_code == 201
    assigned_manager = client.put(
        f"/api/v1/servers/{server_id}/members/{member_id}/roles",
        headers=owner, json={"role_ids": [role_id, manager_role.json()["id"]]},
    )
    assert assigned_manager.status_code == 200
    delegated_admin = client.post(f"/api/v1/servers/{server_id}/roles", headers=friend, json={
        "name": "Admin délégué", "color": "#cc4444", "position": 1,
        "permissions": ["administrator"], "mentionable": False, "hoist": False,
    })
    assert delegated_admin.status_code == 403

    # A custom grant can restore a capability denied by the legacy member default.
    client.put(f"/api/v1/servers/{server_id}/permissions", headers=owner, json={
        "role": "member", "permission": "send_messages", "allowed": False,
    })
    assert client.post(
        f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/messages",
        headers=friend, json={"content": "Autorisé par le rôle personnalisé"},
    ).status_code == 201

    # Channel-specific deny must override a role-level grant.
    override = client.put(
        f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/overrides",
        headers=owner, json={
            "channel_type": "text", "target_type": "role", "target_id": role_id,
            "allow_permissions": [], "deny_permissions": ["send_messages"],
        },
    )
    assert override.status_code == 200
    assert client.post(
        f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/messages",
        headers=friend, json={"content": "Ce message doit être refusé"},
    ).status_code == 403

    # JSON objects are not valid permission lists and must not override a deny.
    from agora_api.models import ServerChannelPermission
    with factory() as db:
        stored_override = db.scalar(select(ServerChannelPermission).where(
            ServerChannelPermission.server_id == UUID(server_id),
            ServerChannelPermission.channel_id == UUID(text_channel["id"]),
            ServerChannelPermission.target_type == "role",
            ServerChannelPermission.target_id == UUID(role_id),
        ))
        assert stored_override is not None
        stored_override.allow_permissions = '{"send_messages": true}'
        stored_override.deny_permissions = '["send_messages"]'
        db.commit()
    assert client.post(
        f"/api/v1/servers/{server_id}/channels/{text_channel['id']}/messages",
        headers=friend, json={"content": "Un objet JSON ne doit pas autoriser"},
    ).status_code == 403

    invite = client.post(f"/api/v1/servers/{server_id}/invites", headers=owner, json={
        "max_uses": 2, "expires_hours": 24,
    })
    assert invite.status_code == 201
    joined = client.post(f"/api/v1/invites/{invite.json()['code']}/accept", headers=guest)
    assert joined.status_code == 200 and joined.json()["joined"] is True

    room = client.post(f"/api/v1/servers/{server_id}/voice-rooms", headers=owner, json={"name": "Vocal test"})
    assert room.status_code == 201
    assert client.get(f"/api/v1/servers/{server_id}/voice-rooms", headers=friend).status_code == 200
    assert client.get("/api/v1/voice/ice-config", headers=owner).status_code == 200

    uploaded = client.post("/api/v1/files", headers=owner, params={"server_id": server_id},
        files={"file": ("capture.png", valid_png(), "image/png")})
    assert uploaded.status_code == 201
    downloaded = client.get(uploaded.json()["url"], headers=friend)
    assert downloaded.status_code == 200

    # Corrupted legacy permission JSON must degrade to no permissions, not crash.
    from agora_api.models import ServerRole
    corrupt_role = client.post(f"/api/v1/servers/{server_id}/roles", headers=owner, json={
        "name": "Rôle corrompu", "color": "#777777", "position": 3,
        "permissions": ["view_channels"], "mentionable": False, "hoist": False,
    })
    assert corrupt_role.status_code == 201
    corrupt_role_id = UUID(corrupt_role.json()["id"])
    with factory() as db:
        stored_role = db.get(ServerRole, corrupt_role_id)
        assert stored_role is not None
        stored_role.permissions = "{invalid-json"
        db.commit()

    listed_roles = client.get(f"/api/v1/servers/{server_id}/roles", headers=owner)
    assert listed_roles.status_code == 200
    assert next(item for item in listed_roles.json() if item["id"] == str(corrupt_role_id))["permissions"] == []
    safe_assignment = client.put(
        f"/api/v1/servers/{server_id}/members/{member_id}/roles",
        headers=owner, json={"role_ids": [str(corrupt_role_id)]},
    )
    assert safe_assignment.status_code == 200

    # A historical non-owner administrator grant must not retain its old bypass.
    historical_admin = client.post(f"/api/v1/servers/{server_id}/roles", headers=owner, json={
        "name": "Ancien administrateur", "color": "#aa3333", "position": 4,
        "permissions": ["administrator"], "mentionable": False, "hoist": False,
    })
    assert historical_admin.status_code == 201
    assigned_historical_admin = client.put(
        f"/api/v1/servers/{server_id}/members/{member_id}/roles",
        headers=owner, json={"role_ids": [historical_admin.json()["id"]]},
    )
    assert assigned_historical_admin.status_code == 200
    forbidden_invite = client.post(
        f"/api/v1/servers/{server_id}/invites", headers=friend,
        json={"max_uses": 1, "expires_hours": 24},
    )
    assert forbidden_invite.status_code == 403


def test_totp_two_factor_login(test_client, monkeypatch) -> None:
    client, factory = test_client
    token = create_account(client, factory, "twofactor@example.test", "two_factor")
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(settings, "setup_secret", "this-is-a-test-secret-longer-than-thirty-two")
    monkeypatch.setattr(settings, "two_factor_encryption_key", Fernet.generate_key().decode())

    setup = client.post("/api/v1/auth/2fa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    from agora_api.account_security import _totp
    raw_secret = base64.b32decode(secret + "=" * (-len(secret) % 8))
    code = _totp(raw_secret)
    enabled = client.post("/api/v1/auth/2fa/enable", headers=headers, json={"code": code})
    assert enabled.status_code == 200

    login = client.post("/api/v1/auth/login", json={
        "email": "twofactor@example.test", "password": "Strong-Test-Password-123",
    })
    assert login.status_code == 200 and login.json()["requires_2fa"] == "true"
    completed = client.post("/api/v1/auth/2fa/login", json={
        "challenge_token": login.json()["challenge_token"], "code": _totp(raw_secret),
    })
    assert completed.status_code == 200
    replayed = client.post("/api/v1/auth/2fa/login", json={
        "challenge_token": login.json()["challenge_token"], "code": _totp(raw_secret),
    })
    assert replayed.status_code == 401
    completed_headers = {"Authorization": f"Bearer {completed.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=completed_headers).status_code == 200
    assert client.get("/api/v1/auth/2fa/status", headers=completed_headers).json()["enabled"] is True
    disabled = client.post("/api/v1/auth/2fa/disable", headers=completed_headers, json={
        "password": "Strong-Test-Password-123", "code": _totp(raw_secret),
    })
    assert disabled.status_code == 200
    assert client.get("/api/v1/auth/2fa/status", headers=completed_headers).json()["enabled"] is False


def test_email_verification_and_password_recovery(test_client, monkeypatch) -> None:
    client, factory = test_client
    from urllib.parse import parse_qs, urlparse
    from agora_api import account_security

    sent: list[str] = []
    monkeypatch.setattr(account_security, "_send_email", lambda recipient, subject, body: sent.append(body))
    registration = client.post("/api/v1/auth/register", json={
        "email": "emailflow@example.test", "username": "email_flow", "handle": "email_flow",
        "account_type": "student", "password": "Strong-Test-Password-123",
    })
    assert registration.status_code == 201
    verify_link = next(line for line in sent[-1].splitlines() if "/verify-email?" in line)
    verify_token = parse_qs(urlparse(verify_link).query)["token"][0]
    verified_email = client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert verified_email.status_code == 200

    target_login = client.post("/api/v1/auth/login", json={
        "email": "emailflow@example.test",
        "password": "Strong-Test-Password-123",
    })
    assert target_login.status_code == 200
    target_card = client.post(
        "/api/v1/auth/school-card",
        headers={"Authorization": f"Bearer {target_login.json()['access_token']}"},
        files={"file": ("carte.png", valid_png(), "image/png")},
    )
    assert target_card.status_code == 201

    admin_token = create_account(client, factory, "emailadmin@example.test", "email_admin")
    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "emailadmin@example.test"))
        target = db.scalar(select(User).where(User.email == "emailflow@example.test"))
        assert admin is not None and target is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        classroom = db.scalar(select(Classroom).where(
            Classroom.establishment == "Établissement de test",
            Classroom.school_year == "2026-2027",
            Classroom.grade == "Terminale",
            Classroom.section == 1,
        ))
        assert classroom is not None
        db.add(ClassEnrollment(
            classroom_id=classroom.id,
            user_id=target.id,
            school_year=classroom.school_year,
        ))
        target_id = str(target.id)
        db.commit()
    approved = client.post(f"/api/v1/auth/verification/{target_id}?status=verified",
        headers={"Authorization": f"Bearer {admin_token}"})
    assert approved.status_code == 200

    reset_request = client.post("/api/v1/auth/password-reset/request", json={"email": "emailflow@example.test"})
    assert reset_request.status_code == 200
    reset_link = next(line for line in sent[-1].splitlines() if "/reset-password?" in line)
    reset_token = parse_qs(urlparse(reset_link).query)["token"][0]
    reset = client.post("/api/v1/auth/password-reset/confirm", json={
        "token": reset_token, "password": "Another-Strong-Password-456",
    })
    assert reset.status_code == 200
    old_login = client.post("/api/v1/auth/login", json={
        "email": "emailflow@example.test", "password": "Strong-Test-Password-123",
    })
    new_login = client.post("/api/v1/auth/login", json={
        "email": "emailflow@example.test", "password": "Another-Strong-Password-456",
    })
    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_legacy_non_student_account_cannot_use_existing_session_or_login(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "legacy-admin@example.test", "legacy_admin")
    with factory() as db:
        user = db.scalar(select(User).where(User.email == "legacy-admin@example.test"))
        assert user is not None
        user.account_type = "admin"
        db.commit()

    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    login = client.post("/api/v1/auth/login", json={
        "email": "legacy-admin@example.test",
        "password": "Strong-Test-Password-123",
    })
    assert login.status_code == 403



def test_class_enrollment_and_admin_appointed_delegate(test_client) -> None:
    client, factory = test_client
    admin_token = create_account(client, factory, "classadmin@example.test", "class_admin")
    student_token = create_account(client, factory, "delegate@example.test", "delegate_student", verified=False)
    with factory() as db:
        student_user = db.scalar(select(User).where(User.email == "delegate@example.test"))
        assert student_user is not None
        student_user.verification_status = "verified"
        student_user.school_establishment = "Établissement AGORA"
        admin_user = db.scalar(select(User).where(User.email == "classadmin@example.test"))
        assert admin_user is not None
        db.add(PlatformRole(user_id=admin_user.id, role="admin"))
        db.commit()

    created = client.post("/api/v1/features/admin/classes", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "school_year": "2026-2027", "grade": "3e", "section": 2,
    })
    assert created.status_code == 201
    classroom_id = created.json()["id"]
    server_id = UUID(created.json()["server_id"])
    enrolled = client.post("/api/v1/features/classes/me", headers={"Authorization": f"Bearer {student_token}"}, json={"classroom_id": classroom_id})
    assert enrolled.status_code == 201

    with factory() as db:
        student = db.scalar(select(User).where(User.email == "delegate@example.test"))
        admin = db.scalar(select(User).where(User.email == "classadmin@example.test"))
        assert student is not None and admin is not None
        student_id = str(student.id)
        server = db.get(Server, server_id)
        student_membership = db.get(ServerMember, (server_id, student.id))
        admin_membership = db.get(ServerMember, (server_id, admin.id))
        assert server is not None and server.owner_user_id == admin.id
        assert student_membership is not None and student_membership.role == "member"
        assert admin_membership is not None and admin_membership.role == "owner"

    appointed = client.post(f"/api/v1/features/admin/classes/{classroom_id}/delegates",
        headers={"Authorization": f"Bearer {admin_token}"}, json={"user_id": student_id})
    assert appointed.status_code == 201
    mine = client.get("/api/v1/features/classes/me", headers={"Authorization": f"Bearer {student_token}"})
    assert mine.json()["is_delegate"] is True


def test_boost_and_server_word_filter_are_enforced(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "boost@example.test", "boost_user")
    headers = {"Authorization": f"Bearer {token}"}
    server = client.post("/api/v1/servers", headers=headers, json={
        "name": "Serveur test", "description": "", "visibility": "public",
    })
    assert server.status_code == 201
    server_id = server.json()["id"]

    boost = client.post(f"/api/v1/features/servers/{server_id}/boost", headers=headers)
    assert boost.status_code == 201
    assert boost.json()["server_role"] == "Booster"
    assert client.get(f"/api/v1/features/servers/{server_id}/boosts", headers=headers).json()["count"] == 1

    added = client.post(f"/api/v1/features/servers/{server_id}/word-filters", headers=headers, json={"word": "spamword"})
    assert added.status_code == 201
    blocked = client.post(f"/api/v1/servers/{server_id}/messages", headers=headers, json={"content": "This contains spamword."})
    assert blocked.status_code == 422
    allowed_substring = client.post(
        f"/api/v1/servers/{server_id}/messages",
        headers=headers,
        json={"content": "This word is part of spamwording."},
    )
    assert allowed_substring.status_code == 201


def test_agora_has_no_paid_subscription_or_appointment_routes(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "freeuser@example.test", "free_user")
    headers = {"Authorization": f"Bearer {token}"}

    # Paid purchase and appointment endpoints must not exist in the free product.
    assert client.get("/api/v1/features/premium/plans", headers=headers).status_code == 404
    assert client.get("/api/v1/features/premium/me", headers=headers).status_code == 404
    assert client.post(
        "/api/v1/features/premium/appointments",
        headers=headers,
        json={"plan": "plus"},
    ).status_code == 404

    # Profile appearance remains available without any subscription.
    appearance = client.get("/api/v1/features/profile/appearance", headers=headers)
    assert appearance.status_code == 200
    assert "accent_color" in appearance.json()


def test_registration_automatically_enrolls_student_in_selected_class(test_client) -> None:
    client, factory = test_client
    admin_token = create_account(client, factory, "bootstrapadmin@example.test", "bootstrap_admin")
    with factory() as db:
        admin_user = db.scalar(select(User).where(User.email == "bootstrapadmin@example.test"))
        assert admin_user is not None
        db.add(PlatformRole(user_id=admin_user.id, role="admin"))
        db.commit()
    classroom = client.post("/api/v1/features/admin/classes", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "school_year": "2026-2027", "grade": "2nde", "section": 1,
    })
    assert classroom.status_code == 201
    registered = client.post("/api/v1/auth/register", json={
        "email": "newstudent@example.test", "username": "New Student", "handle": "new_student",
        "account_type": "student", "classroom_id": classroom.json()["id"],
        "password": "Strong-Test-Password-123",
    })
    assert registered.status_code == 201
    with factory() as db:
        student = db.get(User, registered.json()["id"])
        assert student is not None
        student.email_verified_at = datetime.now(UTC)
        student.verification_status = "verified"
        db.commit()
    login = client.post("/api/v1/auth/login", json={"email": "newstudent@example.test", "password": "Strong-Test-Password-123"})
    assert login.status_code == 200
    mine = client.get("/api/v1/features/classes/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert mine.status_code == 200
    assert mine.json()["classroom"]["name"] == "2nde 1"

def test_rejected_applicant_can_reapply_with_existing_password(test_client) -> None:
    client, factory = test_client
    password = "Strong-Test-Password-123"
    create_account(client, factory, "reapply@example.test", "rejected_user")
    admin_token = create_account(client, factory, "reapply_admin@example.test", "reapply_admin")

    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "reapply_admin@example.test"))
        applicant = db.scalar(select(User).where(User.email == "reapply@example.test"))
        assert admin is not None and applicant is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        applicant_id = str(applicant.id)
        db.commit()

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    rejected = client.post(
        f"/api/v1/auth/verification/{applicant_id}?status=rejected",
        headers=admin_headers,
    )
    assert rejected.status_code == 200
    assert client.post("/api/v1/auth/login", json={
        "email": "reapply@example.test", "password": password,
    }).status_code == 403

    wrong_password = client.post("/api/v1/auth/register", json={
        "email": "reapply@example.test", "username": "reapplied_user",
        "handle": "reapplied_user", "account_type": "student",
        "password": "Wrong-Test-Password-456",
    })
    assert wrong_password.status_code == 409

    reapplication = client.post("/api/v1/auth/register", json={
        "email": "reapply@example.test", "username": "reapplied_user",
        "handle": "reapplied_user", "account_type": "student",
        "password": password,
    })
    assert reapplication.status_code == 201
    assert reapplication.json()["id"] == applicant_id
    assert reapplication.json()["verification_status"] == "pending"

    with factory() as db:
        applicant = db.get(User, applicant_id)
        assert applicant is not None
        assert applicant.username == "reapplied_user"
        assert applicant.handle == "reapplied_user"
        assert applicant.verification_status == "pending"
        assert applicant.email_verified_at is None

    assert client.post("/api/v1/auth/login", json={
        "email": "reapply@example.test", "password": password,
    }).status_code == 200
    pending = client.get("/api/v1/admin/users/pending", headers=admin_headers)
    assert pending.status_code == 200
    assert any(item["id"] == applicant_id for item in pending.json())




def test_login_rate_limit_blocks_repeated_bad_passwords_and_expires(test_client) -> None:
    client, factory = test_client
    create_account(client, factory, "login-limit@example.test", "login_limit")
    bad_payload = {
        "email": "login-limit@example.test",
        "password": "Definitely-Wrong-Password-123",
    }

    for _ in range(5):
        response = client.post("/api/v1/auth/login", json=bad_payload)
        assert response.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={
        "email": "login-limit@example.test",
        "password": "Strong-Test-Password-123",
    })
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0

    from datetime import timedelta
    from agora_api.models import LoginAttempt

    with factory() as db:
        attempts = db.query(LoginAttempt).all()
        # The shared table also contains registration fingerprints.
        assert len(attempts) >= 5
        for attempt in attempts:
            attempt.attempted_at = datetime.now(UTC) - timedelta(minutes=16)
        db.commit()

    allowed_again = client.post("/api/v1/auth/login", json={
        "email": "login-limit@example.test",
        "password": "Strong-Test-Password-123",
    })
    assert allowed_again.status_code == 200


def test_registration_rate_limit_blocks_repeated_account_creation_requests(test_client) -> None:
    client, factory = test_client
    create_account(client, factory, "register-limit@example.test", "register_limit")
    payload = {
        "email": "register-limit@example.test",
        "username": "Another attempt",
        "handle": "another_attempt",
        "account_type": "student",
        "password": "Strong-Test-Password-123",
    }

    for _ in range(4):
        response = client.post("/api/v1/auth/register", json=payload)
        assert response.status_code == 409

    blocked = client.post("/api/v1/auth/register", json={
        **payload,
        "handle": "last_attempt",
    })
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0


def test_password_reset_requests_are_rate_limited_without_email_enumeration(test_client) -> None:
    client, factory = test_client
    create_account(client, factory, "reset-limit@example.test", "reset_limit")
    payload = {"email": "reset-limit@example.test"}

    for _ in range(3):
        response = client.post("/api/v1/auth/password-reset/request", json=payload)
        assert response.status_code == 200
        assert response.json()["sent"] is True

    blocked = client.post("/api/v1/auth/password-reset/request", json=payload)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0

    # Unknown addresses still receive the same generic response before a limit is reached.
    unknown = client.post("/api/v1/auth/password-reset/request", json={
        "email": "unknown-reset@example.test",
    })
    assert unknown.status_code == 200
    assert unknown.json()["sent"] is True


def test_two_factor_login_locks_challenge_after_five_wrong_codes(test_client, monkeypatch) -> None:
    import base64
    import secrets

    client, factory = test_client
    token_key = Fernet.generate_key()
    monkeypatch.setattr(settings, "two_factor_encryption_key", token_key.decode())
    create_account(client, factory, "twofactor-limit@example.test", "twofactor_limit")
    secret = secrets.token_bytes(20)
    encoded_secret = base64.b32encode(secret).decode().rstrip("=")
    encrypted_secret = Fernet(token_key).encrypt(encoded_secret.encode()).decode()

    with factory() as db:
        user = db.scalar(select(User).where(User.email == "twofactor-limit@example.test"))
        assert user is not None
        from agora_api.models import TwoFactorSecret
        db.add(TwoFactorSecret(
            user_id=user.id,
            secret_encrypted=encrypted_secret,
            enabled=True,
        ))
        db.commit()

    challenge = client.post("/api/v1/auth/login", json={
        "email": "twofactor-limit@example.test",
        "password": "Strong-Test-Password-123",
    })
    assert challenge.status_code == 200
    challenge_token = challenge.json()["challenge_token"]
    current_code = account_security._totp(secret)
    wrong_code = f"{(int(current_code) + 1) % 1_000_000:06d}"

    for _ in range(5):
        response = client.post("/api/v1/auth/2fa/login", json={
            "challenge_token": challenge_token,
            "code": wrong_code,
        })
        assert response.status_code == 401

    blocked = client.post("/api/v1/auth/2fa/login", json={
        "challenge_token": challenge_token,
        "code": wrong_code,
    })
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0



def test_workspace_polls_and_collaborative_tasks(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "workspace-tools@example.test", "workspace_tools")
    headers = {"Authorization": f"Bearer {token}"}

    created_poll = client.post("/api/v1/workspace/polls", headers=headers, json={
        "title": "Quelle matière réviser ensemble ?", "options": ["Mathématiques", "Français"],
    })
    assert created_poll.status_code == 201
    poll_id = created_poll.json()["id"]

    poll_list = client.get("/api/v1/workspace/polls", headers=headers)
    assert poll_list.status_code == 200
    assert poll_list.json()[0]["counts"] == [0, 0]
    assert poll_list.json()[0]["my_vote"] is None

    first_vote = client.post(f"/api/v1/workspace/polls/{poll_id}/vote", headers=headers, json={"option_index": 1})
    assert first_vote.status_code == 200
    changed_vote = client.post(f"/api/v1/workspace/polls/{poll_id}/vote", headers=headers, json={"option_index": 0})
    assert changed_vote.status_code == 200
    updated_poll = client.get("/api/v1/workspace/polls", headers=headers).json()[0]
    assert updated_poll["counts"] == [1, 0]
    assert updated_poll["my_vote"] == 0

    created_task = client.post("/api/v1/workspace/tasks", headers=headers, json={
        "title": "Réviser les fractions", "description": "Faire les exercices 1 à 5.",
    })
    assert created_task.status_code == 201
    task_id = created_task.json()["id"]
    task_list = client.get("/api/v1/workspace/tasks", headers=headers)
    assert task_list.status_code == 200
    assert task_list.json()[0]["completed"] is False

    completed = client.post(f"/api/v1/workspace/tasks/{task_id}/complete", headers=headers)
    assert completed.status_code == 200
    finished_task = client.get("/api/v1/workspace/tasks", headers=headers).json()[0]
    assert finished_task["completed"] is True
    assert finished_task["completion_count"] == 1

    reopened = client.delete(f"/api/v1/workspace/tasks/{task_id}/complete", headers=headers)
    assert reopened.status_code == 200
    assert client.get("/api/v1/workspace/tasks", headers=headers).json()[0]["completed"] is False


def test_workspace_forum_topics_and_replies(test_client) -> None:
    client, _factory = test_client
    token = create_account(client, _factory, "workspace-forum@example.test", "workspace_forum")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post("/api/v1/workspace/forum", headers=headers, json={
        "title": "Comment préparer le brevet de maths ?",
        "content": "Je cherche une méthode pour organiser les révisions sur trois semaines.",
        "category": "Révisions",
        "tags": ["brevet", "maths", "brevet"],
    })
    assert created.status_code == 201
    topic_id = created.json()["id"]

    topics = client.get("/api/v1/workspace/forum?q=brevet", headers=headers)
    assert topics.status_code == 200
    assert len(topics.json()) == 1
    assert topics.json()[0]["title"] == "Comment préparer le brevet de maths ?"
    assert topics.json()[0]["tags"] == ["brevet", "maths"]
    assert topics.json()[0]["reply_count"] == 0

    reply = client.post(f"/api/v1/workspace/forum/{topic_id}/replies", headers=headers, json={
        "content": "Commence par faire un planning avec des séances courtes et régulières."
    })
    assert reply.status_code == 201

    replies = client.get(f"/api/v1/workspace/forum/{topic_id}/replies", headers=headers)
    assert replies.status_code == 200
    assert len(replies.json()) == 1
    assert "planning" in replies.json()[0]["content"]

    refreshed = client.get("/api/v1/workspace/forum", headers=headers)
    assert refreshed.status_code == 200
    assert refreshed.json()[0]["reply_count"] == 1

    invalid = client.post(f"/api/v1/workspace/forum/{topic_id}/replies", headers=headers, json={"content": " "})
    assert invalid.status_code == 422


def test_public_profile_exposes_only_public_identity_badges_and_stats(test_client) -> None:
    client, factory = test_client
    token = create_account(client, factory, "public-profile@example.test", "public_profile")
    headers = {"Authorization": f"Bearer {token}"}
    with factory() as db:
        user = db.scalar(select(User).where(User.handle == "public_profile"))
        assert user is not None
        db.add(UserProfile(user_id=user.id, bio="J'aime aider les autres à réviser.", pronouns="iel"))
        db.add(UserBadge(user_id=user.id, badge_key="helpful", reason="Aide régulière", awarded_by=user.id))
        db.add(PlatformRole(user_id=user.id, role="founder"))
        db.add(PlatformRole(user_id=user.id, role="moderator"))
        db.commit()

    response = client.get("/api/v1/profiles/public_profile/public", headers=headers)
    assert response.status_code == 200
    profile = response.json()
    assert profile["username"] == "public_profile"
    assert profile["bio"] == "J'aime aider les autres à réviser."
    assert profile["pronouns"] == "iel"
    assert profile["badges"][0]["key"] == "helpful"
    assert {badge["key"] for badge in profile["role_badges"]} == {"student", "founder", "moderator"}
    assert {badge["label"] for badge in profile["role_badges"]} == {"Élève", "Fondateur AGORA", "Modérateur AGORA"}
    assert all(badge["kind"] in {"account", "platform"} for badge in profile["role_badges"])
    assert profile["stats"] == {"messages": 0, "forum_topics": 0, "forum_replies": 0, "servers": 0}
    assert "email" not in profile
    assert "status" not in profile
    assert "verification_status" not in profile

    missing = client.get("/api/v1/profiles/unknown_profile/public", headers=headers)
    assert missing.status_code == 404



def test_account_deletion_purges_messages_and_private_conversations(test_client, tmp_path) -> None:
    client, factory = test_client
    admin_token = create_account(client, factory, "purgeadmin@example.test", "purge_admin")
    target_token = create_account(client, factory, "purgetarget@example.test", "purge_target")
    with factory() as db:
        admin = db.scalar(select(User).where(User.email == "purgeadmin@example.test"))
        target = db.scalar(select(User).where(User.email == "purgetarget@example.test"))
        assert admin is not None and target is not None
        db.add(PlatformRole(user_id=admin.id, role="admin"))
        low_id, high_id = sorted((admin.id, target.id), key=str)
        conversation = DirectConversation(user_low_id=low_id, user_high_id=high_id)
        db.add(conversation)
        db.flush()
        target_message = DirectMessage(
            conversation_id=conversation.id, sender_id=target.id, content="Message personnel à supprimer",
        )
        other_message = DirectMessage(
            conversation_id=conversation.id, sender_id=admin.id, content="Réponse privée",
        )
        db.add_all([target_message, other_message])
        db.flush()
        attachment = Attachment(
            uploader_id=target.id,
            direct_message_id=target_message.id,
            filename="vocal.ogg",
            storage_key="purge-test-vocal.ogg",
            mime_type="audio/ogg",
            byte_size=4,
            sha256="a" * 64,
        )
        db.add(attachment)
        db.commit()
        target_id = str(target.id)
        attachment_path = settings.attachment_dir / attachment.storage_key
        attachment_path.parent.mkdir(parents=True, exist_ok=True)
        attachment_path.write_bytes(b"test")

    response = client.delete(
        f"/api/v1/admin/accounts/{target_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()["direct_messages_deleted"] == 2
    assert response.json()["attachments_deleted"] == 1
    assert not attachment_path.exists()
    with factory() as db:
        assert db.scalar(select(DirectConversation).where(
            DirectConversation.user_low_id == target.id
        ).limit(1)) is None
        assert db.scalar(select(DirectMessage).where(
            DirectMessage.content.in_(["Message personnel à supprimer", "Réponse privée"])
        ).limit(1)) is None
        deleted = db.get(User, target_id)
        assert deleted is not None
        assert deleted.username == "Compte supprimé"
