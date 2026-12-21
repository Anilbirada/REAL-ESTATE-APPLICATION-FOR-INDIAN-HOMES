"""OTP-only authentication engine tables, session hardening, and safe mobile backfill

Revision ID: a1b2c3d4e5f6
Revises: f6a7b8c9d0e1
Create Date: 2026-12-21 15:40:00.000000

"""
from typing import Sequence, Union
import re
from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _normalize_indian_mobile(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D+", "", raw.strip())
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if len(digits) == 11 and digits[0] == "0" and digits[1] in "6789":
        return f"+91{digits[1:]}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+{digits}"
    return None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Create otp_challenges
    if "otp_challenges" not in existing_tables:
        op.create_table(
            "otp_challenges",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("request_id", sa.String(length=64), nullable=False, unique=True),
            sa.Column("purpose", sa.String(length=32), nullable=False),
            sa.Column("normalized_mobile", sa.String(length=25), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("otp_hash", sa.String(length=128), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("resend_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_resends", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("provider_name", sa.String(length=40), nullable=True),
            sa.Column("provider_request_id", sa.String(length=128), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("user_agent", sa.String(length=300), nullable=True),
            sa.Column("payload_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_otp_challenges_request_id", "otp_challenges", ["request_id"], unique=True)
        op.create_index("ix_otp_challenges_purpose", "otp_challenges", ["purpose"])
        op.create_index("ix_otp_challenges_normalized_mobile", "otp_challenges", ["normalized_mobile"])
        op.create_index("ix_otp_challenges_user_id", "otp_challenges", ["user_id"])
        op.create_index("ix_otp_challenges_status", "otp_challenges", ["status"])
        op.create_index("ix_otp_challenges_expires_at", "otp_challenges", ["expires_at"])
        op.create_index("ix_otp_challenges_provider_request_id", "otp_challenges", ["provider_request_id"])
        op.create_index("ix_otp_challenges_ip_address", "otp_challenges", ["ip_address"])
        op.create_index("ix_otp_challenges_created_at", "otp_challenges", ["created_at"])
        op.create_index(
            "ix_otp_challenges_mobile_purpose_status",
            "otp_challenges",
            ["normalized_mobile", "purpose", "status"],
        )
        op.create_index(
            "ix_otp_challenges_mobile_created",
            "otp_challenges",
            ["normalized_mobile", "created_at"],
        )
        op.create_index("ix_otp_challenges_ip_created", "otp_challenges", ["ip_address", "created_at"])

    # 2. Create sms_delivery_logs
    if "sms_delivery_logs" not in existing_tables:
        op.create_table(
            "sms_delivery_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("challenge_id", sa.Integer(), sa.ForeignKey("otp_challenges.id", ondelete="SET NULL"), nullable=True),
            sa.Column("request_id", sa.String(length=64), nullable=True),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("normalized_mobile", sa.String(length=25), nullable=False),
            sa.Column("purpose", sa.String(length=32), nullable=False),
            sa.Column("provider_request_id", sa.String(length=128), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="queued"),
            sa.Column("http_status", sa.Integer(), nullable=True),
            sa.Column("error_code", sa.String(length=64), nullable=True),
            sa.Column("error_message", sa.String(length=500), nullable=True),
            sa.Column("sender_id", sa.String(length=20), nullable=True),
            sa.Column("template_id", sa.String(length=100), nullable=True),
            sa.Column("dlt_entity_id", sa.String(length=64), nullable=True),
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_sms_delivery_logs_challenge_id", "sms_delivery_logs", ["challenge_id"])
        op.create_index("ix_sms_delivery_logs_request_id", "sms_delivery_logs", ["request_id"])
        op.create_index("ix_sms_delivery_logs_provider", "sms_delivery_logs", ["provider"])
        op.create_index("ix_sms_delivery_logs_normalized_mobile", "sms_delivery_logs", ["normalized_mobile"])
        op.create_index("ix_sms_delivery_logs_provider_request_id", "sms_delivery_logs", ["provider_request_id"])
        op.create_index("ix_sms_delivery_logs_status", "sms_delivery_logs", ["status"])
        op.create_index("ix_sms_delivery_logs_created_at", "sms_delivery_logs", ["created_at"])

    # 3. Create authentication_audit_logs
    if "authentication_audit_logs" not in existing_tables:
        op.create_table(
            "authentication_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("normalized_mobile", sa.String(length=25), nullable=True),
            sa.Column("event_type", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("user_agent", sa.String(length=300), nullable=True),
            sa.Column("request_id", sa.String(length=64), nullable=True),
            sa.Column("details_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_authentication_audit_logs_user_id", "authentication_audit_logs", ["user_id"])
        op.create_index("ix_authentication_audit_logs_normalized_mobile", "authentication_audit_logs", ["normalized_mobile"])
        op.create_index("ix_authentication_audit_logs_event_type", "authentication_audit_logs", ["event_type"])
        op.create_index("ix_authentication_audit_logs_status", "authentication_audit_logs", ["status"])
        op.create_index("ix_authentication_audit_logs_ip_address", "authentication_audit_logs", ["ip_address"])
        op.create_index("ix_authentication_audit_logs_request_id", "authentication_audit_logs", ["request_id"])
        op.create_index("ix_authentication_audit_logs_created_at", "authentication_audit_logs", ["created_at"])
        op.create_index(
            "ix_auth_audit_ip_event_created",
            "authentication_audit_logs",
            ["ip_address", "event_type", "created_at"],
        )

    # 4. Extend user_sessions for immediate revocation, rotation reuse detection, and recent-auth checks
    if "user_sessions" in existing_tables:
        sess_cols = {c["name"] for c in inspector.get_columns("user_sessions")}
        with op.batch_alter_table("user_sessions") as batch_op:
            if "session_id" not in sess_cols:
                batch_op.add_column(sa.Column("session_id", sa.String(length=64), nullable=True))
            if "prev_refresh_jti" not in sess_cols:
                batch_op.add_column(sa.Column("prev_refresh_jti", sa.String(length=64), nullable=True))
            if "revoked_at" not in sess_cols:
                batch_op.add_column(sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))
            if "rotated_at" not in sess_cols:
                batch_op.add_column(sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True))
            if "last_used_at" not in sess_cols:
                batch_op.add_column(sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True))
            if "auth_time" not in sess_cols:
                batch_op.add_column(sa.Column("auth_time", sa.DateTime(timezone=True), nullable=True))
            if "absolute_expires_at" not in sess_cols:
                batch_op.add_column(sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=True))

    # 5. Make users.password_hash nullable (existing password hashes are preserved, never deleted)
    if "users" in existing_tables:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "password_hash",
                existing_type=sa.String(length=255),
                nullable=True,
            )

        # 6. Safe, idempotent backfill of normalized_mobile for accounts with UNIQUE VERIFIED mobiles only.
        # Unverified numbers or duplicates are NEVER auto-merged or auto-verified.
        rows = bind.execute(
            sa.text(
                "SELECT id, phone, normalized_mobile, mobile_verified FROM users WHERE deleted_at IS NULL"
            )
        ).fetchall()
        already_taken: set[str] = {r[2] for r in rows if r[2]}
        candidates: dict[str, list[int]] = {}
        for uid, phone, norm_mob, mob_ver in rows:
            if not mob_ver or norm_mob:
                continue
            cand = _normalize_indian_mobile(phone)
            if cand and cand not in already_taken:
                candidates.setdefault(cand, []).append(uid)

        for cand_mobile, uids in candidates.items():
            if len(uids) == 1:
                bind.execute(
                    sa.text("UPDATE users SET normalized_mobile = :m WHERE id = :uid"),
                    {"m": cand_mobile, "uid": uids[0]},
                )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "user_sessions" in existing_tables:
        sess_cols = {c["name"] for c in inspector.get_columns("user_sessions")}
        with op.batch_alter_table("user_sessions") as batch_op:
            for col in (
                "absolute_expires_at",
                "auth_time",
                "last_used_at",
                "rotated_at",
                "revoked_at",
                "prev_refresh_jti",
                "session_id",
            ):
                if col in sess_cols:
                    batch_op.drop_column(col)

    for tbl in ("authentication_audit_logs", "sms_delivery_logs", "otp_challenges"):
        if tbl in existing_tables:
            op.drop_table(tbl)
