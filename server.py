#!/usr/bin/env python3
"""Small, dependency-free LAN speed test server."""

from __future__ import annotations

import json
import ipaddress
import math
import os
import re
import secrets
import sqlite3
import socket
import threading
import time
import sys
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
USERNAME = os.environ.get("SPEEDTEST_USER", "admin")
PASSWORD = os.environ.get("SPEEDTEST_PASSWORD", "")
COOKIE_SECURE = os.environ.get("SPEEDTEST_COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes", "on"}
TRUST_PROXY = os.environ.get("SPEEDTEST_TRUST_PROXY", "false").strip().lower() in {"1", "true", "yes", "on"}
HOST = os.environ.get("SPEEDTEST_HOST", "0.0.0.0")
PORT = int(os.environ.get("SPEEDTEST_PORT", "8787"))
SESSIONS: dict[str, float] = {}
SESSION_TTL = 12 * 60 * 60
DOWNLOAD_CHUNK = secrets.token_bytes(1024 * 1024)
MAX_UPLOAD = 512 * 1024 * 1024
UPLOAD_READ_CHUNK = 1024 * 1024
UPLOAD_STATS_BATCH = 4 * 1024 * 1024
DATA_DIR = Path(os.environ.get("SPEEDTEST_DATA_DIR", str(ROOT)))
HISTORY_DB = DATA_DIR / "history.sqlite3"
UPLOAD_TESTS: dict[str, dict[str, float | int | None]] = {}
UPLOAD_TESTS_LOCK = threading.Lock()


def init_history() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(HISTORY_DB) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            completed_at TEXT NOT NULL,
            source_ip TEXT NOT NULL,
            download_mbps REAL NOT NULL,
            upload_mbps REAL NOT NULL,
            download_bytes INTEGER NOT NULL,
            upload_bytes INTEGER NOT NULL,
            download_seconds REAL NOT NULL,
            upload_seconds REAL NOT NULL,
            latency_ms REAL,
            jitter_ms REAL,
            loss_pct REAL
        )""")
        existing = {row[1] for row in db.execute("PRAGMA table_info(tests)")}
        for column in ("latency_ms", "jitter_ms", "loss_pct"):
            if column not in existing:
                db.execute(f"ALTER TABLE tests ADD COLUMN {column} REAL")
        if "display_unit" not in existing:
            db.execute("ALTER TABLE tests ADD COLUMN display_unit TEXT NOT NULL DEFAULT 'Mbps'")


class Handler(BaseHTTPRequestHandler):
    server_version = "LanSpeed/1.0"
    protocol_version = "HTTP/1.1"

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def log_message(self, fmt: str, *args: object) -> None:
        # Keep useful access records without exposing passwords or cookies.
        print(f"[{self.log_date_time_string()}] {self._client_ip()} {fmt % args}", flush=True)

    def _client_ip(self) -> str:
        if TRUST_PROXY:
            forwarded = self.headers.get("X-Forwarded-For", "").split(",", 1)[0].strip()
            try:
                return ipaddress.ip_address(forwarded).compressed
            except ValueError:
                pass
        return self.client_address[0]

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _session_token(self) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
            morsel = cookie.get("lan_speed_session")
            return morsel.value if morsel else None
        except Exception:
            return None

    def _authenticated(self) -> bool:
        token = self._session_token()
        expires = SESSIONS.get(token or "")
        if expires is None:
            return False
        if expires < time.time():
            SESSIONS.pop(token or "", None)
            return False
        SESSIONS[token or ""] = time.time() + SESSION_TTL
        return True

    def _require_auth(self) -> bool:
        if self._authenticated():
            return True
        self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "请先登录"})
        return False

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        icons = {
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
            "/favicon.ico": ("favicon.ico", "image/x-icon"),
            "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
        }
        if parsed.path in icons:
            name, content_type = icons[parsed.path]
            body = (ROOT / name).read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/":
            body = (ROOT / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/me":
            if not self._require_auth():
                return
            ip = self._client_ip()
            self._send_json(HTTPStatus.OK, {"ip": ip, "username": USERNAME, "is_loopback": ip in {"127.0.0.1", "::1"}})
            return

        if parsed.path == "/api/ping":
            if not self._require_auth():
                return
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.end_headers()
            return

        if parsed.path == "/api/history":
            if not self._require_auth():
                return
            with sqlite3.connect(HISTORY_DB) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute("""SELECT completed_at, source_ip, download_mbps, upload_mbps,
                    download_bytes, upload_bytes, download_seconds, upload_seconds,
                    latency_ms, jitter_ms, loss_pct, display_unit
                    FROM tests ORDER BY id DESC LIMIT 30""").fetchall()
            self._send_json(HTTPStatus.OK, {"items": [dict(row) for row in rows]})
            return

        if parsed.path == "/api/upload/stats":
            if not self._require_auth():
                return
            test_id = parse_qs(parsed.query).get("id", [""])[0]
            with UPLOAD_TESTS_LOCK:
                stats = UPLOAD_TESTS.get(test_id)
                if stats is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "找不到本次上传测试"})
                    return
                now = time.perf_counter()
                first = stats["first"]
                last = stats["last"]
                elapsed = max(0.001, ((last or now) - (first or now)))
                payload = {
                    "received_bytes": int(stats["bytes"] or 0),
                    "active": int(stats["active"] or 0),
                    "elapsed_seconds": elapsed,
                }
            self._send_json(HTTPStatus.OK, payload)
            return

        if parsed.path == "/api/download":
            if not self._require_auth():
                return
            try:
                size = int(parse_qs(parsed.query).get("bytes", ["16777216"])[0])
            except (ValueError, IndexError):
                size = 16777216
            size = max(1, min(size, 64 * 1024 * 1024))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                remaining = size
                while remaining:
                    part = DOWNLOAD_CHUNK[: min(remaining, len(DOWNLOAD_CHUNK))]
                    self.wfile.write(part)
                    remaining -= len(part)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "未找到"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/login":
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > 4096:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "请求无效"})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "请求无效"})
                return
            if body.get("username") != USERNAME or body.get("password") != PASSWORD:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "账号或密码不正确"})
                return
            token = secrets.token_urlsafe(32)
            SESSIONS[token] = time.time() + SESSION_TTL
            payload = json.dumps({"ok": True}).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            cookie = f"lan_speed_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_TTL}"
            if COOKIE_SECURE:
                cookie += "; Secure"
            self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(payload)
            return

        if parsed.path == "/api/logout":
            token = self._session_token()
            if token:
                SESSIONS.pop(token, None)
            payload = b'{"ok":true}'
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            cookie = "lan_speed_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
            if COOKIE_SECURE:
                cookie += "; Secure"
            self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(payload)
            return

        if parsed.path == "/api/upload/start":
            if not self._require_auth():
                return
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                test_id = str(body.get("id", ""))
                if not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", test_id):
                    raise ValueError("invalid upload test id")
            except (ValueError, json.JSONDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "上传测试编号无效"})
                return
            now = time.perf_counter()
            with UPLOAD_TESTS_LOCK:
                expired = [key for key, value in UPLOAD_TESTS.items() if now - float(value["created"]) > 300]
                for key in expired:
                    UPLOAD_TESTS.pop(key, None)
                UPLOAD_TESTS[test_id] = {"created": now, "bytes": 0, "active": 0, "first": None, "last": None}
            self._send_json(HTTPStatus.CREATED, {"ok": True})
            return

        if parsed.path == "/api/history":
            if not self._require_auth():
                return
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length <= 0 or length > 4096:
                    raise ValueError("invalid body size")
                body = json.loads(self.rfile.read(length))
                download_bytes = int(body["download_bytes"])
                upload_bytes = int(body["upload_bytes"])
                download_seconds = float(body["download_seconds"])
                upload_seconds = float(body["upload_seconds"])
                download_mbps = float(body["download_mbps"])
                upload_mbps = float(body["upload_mbps"])
                display_unit = body.get("display_unit", "Mbps")
                if display_unit not in {"Mbps", "MB/s"}:
                    raise ValueError("invalid display unit")
                latency_ms = None if body.get("latency_ms") is None else float(body["latency_ms"])
                jitter_ms = None if body.get("jitter_ms") is None else float(body["jitter_ms"])
                loss_pct = float(body["loss_pct"])
                numeric_values = [download_seconds, upload_seconds, download_mbps, upload_mbps, loss_pct]
                numeric_values.extend(value for value in (latency_ms, jitter_ms) if value is not None)
                if (min(download_bytes, upload_bytes) < 0 or min(download_seconds, upload_seconds) <= 0
                        or any(not math.isfinite(value) for value in numeric_values)
                        or any(value is not None and value < 0 for value in (latency_ms, jitter_ms))
                        or not 0 <= loss_pct <= 100):
                    raise ValueError("invalid measurement")
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "记录数据无效"})
                return
            completed_at = time.strftime("%Y-%m-%d %H:%M:%S")
            with sqlite3.connect(HISTORY_DB) as db:
                db.execute("""INSERT INTO tests (completed_at, source_ip, download_mbps, upload_mbps,
                    download_bytes, upload_bytes, download_seconds, upload_seconds,
                    latency_ms, jitter_ms, loss_pct, display_unit)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                    completed_at, self._client_ip(), download_mbps, upload_mbps,
                    download_bytes, upload_bytes, download_seconds, upload_seconds,
                    latency_ms, jitter_ms, loss_pct, display_unit,
                ))
                db.execute("DELETE FROM tests WHERE id NOT IN (SELECT id FROM tests ORDER BY id DESC LIMIT 500)")
            self._send_json(HTTPStatus.CREATED, {"ok": True, "completed_at": completed_at})
            return

        if parsed.path == "/api/upload":
            if not self._require_auth():
                return
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                self._send_json(HTTPStatus.LENGTH_REQUIRED, {"error": "需要 Content-Length"})
                return
            if length <= 0 or length > MAX_UPLOAD:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "上传数据大小无效"})
                return
            test_id = self.headers.get("X-Speedtest-Id", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", test_id):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "上传测试编号无效"})
                return
            with UPLOAD_TESTS_LOCK:
                stats = UPLOAD_TESTS.get(test_id)
                if stats is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "上传测试尚未初始化"})
                    return
                stats["active"] = int(stats["active"] or 0) + 1
            remaining = length
            started = time.perf_counter()
            buffer = bytearray(UPLOAD_READ_CHUNK)
            buffer_view = memoryview(buffer)
            pending_bytes = 0
            pending_first: float | None = None
            pending_last: float | None = None

            def flush_progress() -> None:
                nonlocal pending_bytes, pending_first, pending_last
                if not pending_bytes:
                    return
                with UPLOAD_TESTS_LOCK:
                    current = UPLOAD_TESTS.get(test_id)
                    if current is not None:
                        current["bytes"] = int(current["bytes"] or 0) + pending_bytes
                        if pending_first is not None:
                            current_first = current["first"]
                            current["first"] = (
                                pending_first if current_first is None
                                else min(float(current_first), pending_first)
                            )
                        if pending_last is not None:
                            current_last = current["last"]
                            current["last"] = (
                                pending_last if current_last is None
                                else max(float(current_last), pending_last)
                            )
                pending_bytes = 0
                pending_first = None
                pending_last = None

            try:
                while remaining:
                    chunk_size = min(remaining, len(buffer_view))
                    bytes_read = self.rfile.readinto(buffer_view[:chunk_size])
                    if not bytes_read:
                        break
                    remaining -= bytes_read
                    received_at = time.perf_counter()
                    pending_bytes += bytes_read
                    pending_first = pending_first or received_at
                    pending_last = received_at
                    if pending_bytes >= UPLOAD_STATS_BATCH or remaining == 0:
                        flush_progress()
            except (ConnectionResetError, OSError):
                flush_progress()
                with UPLOAD_TESTS_LOCK:
                    stats = UPLOAD_TESTS.get(test_id)
                    if stats is not None:
                        stats["active"] = max(0, int(stats["active"] or 1) - 1)
                self.log_message("upload interrupted after %d/%d bytes", length - remaining, length)
                return
            flush_progress()
            with UPLOAD_TESTS_LOCK:
                stats = UPLOAD_TESTS.get(test_id)
                if stats is not None:
                    stats["active"] = max(0, int(stats["active"] or 1) - 1)
            if remaining:
                self.log_message("upload incomplete: %d/%d bytes", length - remaining, length)
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "上传未完成"})
                return
            elapsed = max(time.perf_counter() - started, 0.001)
            self.log_message("upload received %d bytes in %.3fs (%.1f Mbps)", length, elapsed, length * 8 / elapsed / 1_000_000)
            self._send_json(HTTPStatus.OK, {"received": length})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "未找到"})


class LANThreadingHTTPServer(ThreadingHTTPServer):
    request_queue_size = 64

    def get_request(self):
        request, client_address = super().get_request()
        self._tune_socket(request)
        return request, client_address

    @staticmethod
    def _tune_socket(sock: socket.socket) -> None:
        # Keep the OS TCP window autotuning enabled. Fixed SO_RCVBUF/SO_SNDBUF
        # values can cap throughput on high-bandwidth or higher-latency links.
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass


if __name__ == "__main__":
    if not PASSWORD:
        print("设置 SPEEDTEST_PASSWORD 后再启动测速服务。", file=sys.stderr)
        raise SystemExit(2)
    init_history()
    print(f"局域网测速已启动: http://{HOST}:{PORT}")
    print("访问日志会显示连接来源 IP。请勿将此服务端口转发到公网。")
    try:
        LANThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\n测速服务已停止。")
