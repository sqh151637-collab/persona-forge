from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from persona_forge.crypto import SecretBox
from persona_forge.identity.generator import identity_to_yaml
from persona_forge.logging_setup import secret_registry
from persona_forge.models import (
    GeoIPResult,
    IdentitySpec,
    ProfileRecord,
    ProxyConfigInput,
    ProxyConfigPublic,
    RuntimeState,
    ValidationReport,
    utc_now_iso,
)


class ProfileStore:
    """SQLite-backed profile store with encrypted proxy passwords and isolated per-profile directories."""

    def __init__(self, db_path: Path, profiles_dir: Path, secret_box: SecretBox) -> None:
        self.db_path = db_path
        self.profiles_dir = profiles_dir
        self.secret_box = secret_box
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    engine TEXT NOT NULL DEFAULT 'camoucat',
                    user_data_dir TEXT NOT NULL,
                    identity_json TEXT NOT NULL,
                    proxy_enabled INTEGER NOT NULL DEFAULT 0,
                    proxy_scheme TEXT NOT NULL DEFAULT 'http',
                    proxy_host TEXT NOT NULL DEFAULT '',
                    proxy_port INTEGER NOT NULL DEFAULT 0,
                    proxy_username TEXT,
                    proxy_password_enc TEXT,
                    geoip_json TEXT,
                    validation_json TEXT,
                    runtime_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS validation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    overall_status TEXT NOT NULL,
                    can_launch INTEGER NOT NULL,
                    report_json TEXT NOT NULL,
                    checked_at TEXT NOT NULL,
                    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
                );
                """
            )

    def profile_dir(self, profile_id: str) -> Path:
        return self.profiles_dir / profile_id

    def write_identity_files(self, profile_id: str, identity: IdentitySpec) -> Path:
        pdir = self.profile_dir(profile_id)
        udd = pdir / "user-data-dir"
        pdir.mkdir(parents=True, exist_ok=True)
        udd.mkdir(parents=True, exist_ok=True)
        (pdir / "identity.yaml").write_text(identity_to_yaml(identity), encoding="utf-8")
        (pdir / "identity.json").write_text(
            json.dumps(identity.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return udd

    def _row_to_profile(self, row: sqlite3.Row) -> ProfileRecord:
        identity = IdentitySpec.model_validate_json(row["identity_json"])
        proxy = ProxyConfigPublic(
            enabled=bool(row["proxy_enabled"]),
            scheme=row["proxy_scheme"],
            host=row["proxy_host"],
            port=int(row["proxy_port"]),
            username=row["proxy_username"],
            has_password=bool(row["proxy_password_enc"]),
        )
        geoip = GeoIPResult.model_validate_json(row["geoip_json"]) if row["geoip_json"] else None
        validation = (
            ValidationReport.model_validate_json(row["validation_json"])
            if row["validation_json"]
            else None
        )
        runtime = RuntimeState.model_validate_json(row["runtime_json"])
        return ProfileRecord(
            id=row["id"],
            name=row["name"],
            notes=row["notes"],
            engine=row["engine"],
            user_data_dir=row["user_data_dir"],
            identity=identity,
            proxy=proxy,
            geoip=geoip,
            validation=validation,
            runtime=runtime,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(
        self,
        profile_id: str,
        name: str,
        notes: str,
        engine: str,
        identity: IdentitySpec,
        proxy: ProxyConfigInput | None,
        validation: ValidationReport,
    ) -> ProfileRecord:
        udd = self.write_identity_files(profile_id, identity)
        now = utc_now_iso()
        p = proxy or ProxyConfigInput()
        if p.password:
            secret_registry.register(p.password)
        enc_pw = self.secret_box.encrypt(p.password) if p.password else None
        runtime = RuntimeState(status="stopped")

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO profiles (
                    id, name, notes, engine, user_data_dir, identity_json,
                    proxy_enabled, proxy_scheme, proxy_host, proxy_port,
                    proxy_username, proxy_password_enc, geoip_json,
                    validation_json, runtime_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    name,
                    notes,
                    engine,
                    str(udd),
                    identity.model_dump_json(),
                    int(p.enabled),
                    p.scheme,
                    p.host,
                    int(p.port),
                    p.username,
                    enc_pw,
                    None,
                    validation.model_dump_json(),
                    runtime.model_dump_json(),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO validation_history (profile_id, overall_status, can_launch, report_json, checked_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    validation.overall_status,
                    int(validation.can_launch),
                    validation.model_dump_json(),
                    validation.checked_at,
                ),
            )
        rec = self.get(profile_id)
        assert rec is not None
        return rec

    def get(self, profile_id: str) -> ProfileRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        return self._row_to_profile(row) if row else None

    def list_all(self) -> list[ProfileRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM profiles ORDER BY created_at DESC").fetchall()
        return [self._row_to_profile(r) for r in rows]

    def get_decrypted_proxy_password(self, profile_id: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT proxy_password_enc FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        if not row or not row["proxy_password_enc"]:
            return None
        pw = self.secret_box.decrypt(row["proxy_password_enc"])
        if pw:
            secret_registry.register(pw)
        return pw

    def update(
        self,
        profile_id: str,
        *,
        name: str | None = None,
        notes: str | None = None,
        engine: str | None = None,
        identity: IdentitySpec | None = None,
        proxy: ProxyConfigInput | None = None,
        validation: ValidationReport | None = None,
    ) -> ProfileRecord:
        existing = self.get(profile_id)
        if existing is None:
            raise KeyError(f"Profile '{profile_id}' not found")

        new_name = name if name is not None else existing.name
        new_notes = notes if notes is not None else existing.notes
        new_engine = engine if engine is not None else existing.engine
        new_identity = identity if identity is not None else existing.identity
        if identity is not None:
            self.write_identity_files(profile_id, new_identity)

        with self._connect() as conn:
            cur_row = conn.execute(
                "SELECT proxy_enabled, proxy_scheme, proxy_host, proxy_port, proxy_username, proxy_password_enc FROM profiles WHERE id = ?",
                (profile_id,),
            ).fetchone()
            assert cur_row is not None

            if proxy is not None:
                p_enabled = int(proxy.enabled)
                p_scheme = proxy.scheme
                p_host = proxy.host
                p_port = int(proxy.port)
                p_user = proxy.username
                if proxy.password is not None:
                    if proxy.password == "":
                        p_pw_enc = None
                    else:
                        secret_registry.register(proxy.password)
                        p_pw_enc = self.secret_box.encrypt(proxy.password)
                else:
                    # Keep existing encrypted password when omitted in partial update
                    p_pw_enc = cur_row["proxy_password_enc"]
            else:
                p_enabled = cur_row["proxy_enabled"]
                p_scheme = cur_row["proxy_scheme"]
                p_host = cur_row["proxy_host"]
                p_port = cur_row["proxy_port"]
                p_user = cur_row["proxy_username"]
                p_pw_enc = cur_row["proxy_password_enc"]

            val_json = validation.model_dump_json() if validation else (
                existing.validation.model_dump_json() if existing.validation else None
            )
            now = utc_now_iso()
            conn.execute(
                """
                UPDATE profiles SET
                    name = ?, notes = ?, engine = ?, identity_json = ?,
                    proxy_enabled = ?, proxy_scheme = ?, proxy_host = ?, proxy_port = ?,
                    proxy_username = ?, proxy_password_enc = ?, validation_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_name,
                    new_notes,
                    new_engine,
                    new_identity.model_dump_json(),
                    p_enabled,
                    p_scheme,
                    p_host,
                    p_port,
                    p_user,
                    p_pw_enc,
                    val_json,
                    now,
                    profile_id,
                ),
            )
            if validation is not None:
                conn.execute(
                    """
                    INSERT INTO validation_history (profile_id, overall_status, can_launch, report_json, checked_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        profile_id,
                        validation.overall_status,
                        int(validation.can_launch),
                        validation.model_dump_json(),
                        validation.checked_at,
                    ),
                )
        updated = self.get(profile_id)
        assert updated is not None
        return updated

    def save_validation(self, profile_id: str, report: ValidationReport) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET validation_json = ?, updated_at = ? WHERE id = ?",
                (report.model_dump_json(), now, profile_id),
            )
            conn.execute(
                """
                INSERT INTO validation_history (profile_id, overall_status, can_launch, report_json, checked_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    report.overall_status,
                    int(report.can_launch),
                    report.model_dump_json(),
                    report.checked_at,
                ),
            )

    def save_geoip(self, profile_id: str, geoip: GeoIPResult) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET geoip_json = ?, updated_at = ? WHERE id = ?",
                (geoip.model_dump_json(), now, profile_id),
            )

    def save_runtime(self, profile_id: str, runtime: RuntimeState) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET runtime_json = ?, updated_at = ? WHERE id = ?",
                (runtime.model_dump_json(), now, profile_id),
            )

    def reset_all_runtime_states(self) -> None:
        stopped = RuntimeState(status="stopped").model_dump_json()
        with self._connect() as conn:
            conn.execute("UPDATE profiles SET runtime_json = ?", (stopped,))

    def delete(self, profile_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            deleted = cur.rowcount > 0
        pdir = self.profile_dir(profile_id)
        if pdir.exists():
            shutil.rmtree(pdir, ignore_errors=True)
        return deleted

    def read_identity_yaml(self, profile_id: str) -> str:
        p = self.profile_dir(profile_id) / "identity.yaml"
        if p.exists():
            return p.read_text(encoding="utf-8")
        rec = self.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        return identity_to_yaml(rec.identity)
