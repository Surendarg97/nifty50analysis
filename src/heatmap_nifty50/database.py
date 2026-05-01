from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from heatmap_nifty50.config import DATABASE_PATH, DATA_DIR


class Database:
    def __init__(self, path: Path = DATABASE_PATH) -> None:
        self.path = path
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._initialize_schema()

    def _initialize_schema(self) -> None:
        with self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contribution_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    snapshot TEXT NOT NULL
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chart_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    email TEXT,
                    created_at TEXT NOT NULL,
                    last_login TEXT,
                    is_active BOOLEAN DEFAULT 1
                )
                """
            )

    def save_setting(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (key, value, datetime.utcnow().isoformat(timespec="seconds")),
            )

    def get_setting(self, key: str) -> Optional[str]:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def delete_setting(self, key: str) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM settings WHERE key = ?", (key,))

    def save_access_token(self, token: str) -> None:
        self.save_setting("access_token", token)

    def load_access_token(self) -> Optional[str]:
        return self.get_setting("access_token")

    def clear_access_token(self) -> None:
        self.delete_setting("access_token")

    def save_contribution_snapshot(self, snapshot: Dict[str, Any]) -> None:
        payload = json.dumps(snapshot, default=str)
        with self.conn:
            self.conn.execute(
                "INSERT INTO contribution_history (timestamp, snapshot) VALUES (?, ?)",
                (datetime.utcnow().isoformat(timespec="seconds"), payload),
            )

    def get_contribution_history(self, limit: int = 240) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT timestamp, snapshot FROM contribution_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            {"timestamp": row["timestamp"], **json.loads(row["snapshot"])}
            for row in reversed(rows)
        ]

    def save_chart_history(self, name: str, payload: Dict[str, Any]) -> None:
        data = json.dumps(payload, default=str)
        with self.conn:
            self.conn.execute(
                "INSERT INTO chart_history (name, timestamp, payload) VALUES (?, ?, ?)",
                (name, datetime.utcnow().isoformat(timespec="seconds"), data),
            )

    def get_chart_history(self, name: str, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT timestamp, payload FROM chart_history WHERE name = ? ORDER BY id DESC LIMIT ?", (name, limit)
        ).fetchall()
        return [
            {"timestamp": row["timestamp"], **json.loads(row["payload"])}
            for row in reversed(rows)
        ]

    # User Management Methods
    def _hash_password(self, password: str, salt: str) -> str:
        """Hash password with salt using SHA-256"""
        return hashlib.sha256((password + salt).encode()).hexdigest()

    def _generate_salt(self) -> str:
        """Generate a random salt"""
        return os.urandom(32).hex()

    def create_user(self, username: str, password: str, first_name: str, last_name: str, email: str = None) -> bool:
        """Create a new user account"""
        try:
            salt = self._generate_salt()
            password_hash = self._hash_password(password, salt)

            with self.conn:
                self.conn.execute(
                    """
                    INSERT INTO users (username, password_hash, salt, first_name, last_name, email, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (username.lower(), password_hash, salt, first_name, last_name, email,
                     datetime.utcnow().isoformat(timespec="seconds"))
                )
            return True
        except sqlite3.IntegrityError:
            return False  # Username already exists

    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user and return user info if successful"""
        row = self.conn.execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1",
            (username.lower(),)
        ).fetchone()

        if row and self._verify_password(password, row["password_hash"], row["salt"]):
            # Update last login
            with self.conn:
                self.conn.execute(
                    "UPDATE users SET last_login = ? WHERE id = ?",
                    (datetime.utcnow().isoformat(timespec="seconds"), row["id"])
                )
            return dict(row)
        return None

    def _verify_password(self, password: str, stored_hash: str, salt: str) -> bool:
        """Verify password against stored hash"""
        return self._hash_password(password, salt) == stored_hash

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user information by username"""
        row = self.conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.lower(),)
        ).fetchone()
        return dict(row) if row else None

    def update_user_password(self, username: str, new_password: str) -> bool:
        """Update user password"""
        try:
            salt = self._generate_salt()
            password_hash = self._hash_password(new_password, salt)

            with self.conn:
                self.conn.execute(
                    "UPDATE users SET password_hash = ?, salt = ? WHERE username = ?",
                    (password_hash, salt, username.lower())
                )
            return True
        except:
            return False

    def get_all_users(self) -> List[Dict[str, Any]]:
        """Get all users (admin function)"""
        rows = self.conn.execute("SELECT id, username, first_name, last_name, email, created_at, last_login, is_active FROM users").fetchall()
        return [dict(row) for row in rows]


db = Database()
