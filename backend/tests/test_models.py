from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from agora_api.models import Base, User


def test_initial_identity_schema_can_be_created() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    table_names = set(inspect(engine).get_table_names())
    assert {"users", "user_sessions"} <= table_names


def test_user_defaults_and_session_relationship() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        user = User(
            email="eleve@example.test",
            username="Élève test",
            handle="eleve-test",
            account_type="student",
            password_hash="argon2id-test-hash",
        )
        session.add(user)
        session.commit()

        stored = session.get(User, user.id)
        assert stored is not None
        assert stored.verification_status == "pending"
        assert stored.account_type == "student"
