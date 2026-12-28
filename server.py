#!/usr/bin/env python3
"""Lightweight H5 music delivery server with dynamic download control and admin panel.

- Client delivery: /, /?id=<id>, /?ids=<id1>,<id2>
- Bespoke service menu page: /menu
- Secret admin page: configured via songs/admin.json ("adminPath", default "/fly-admin")
- Server-side download enforcement & live config reload (no restart required)

Usage:
  python3 server.py                 # listens on 0.0.0.0:8080
  python3 server.py --port 3000     # custom port
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import io
import json
import mimetypes
import os
import random
import re
import secrets
import tempfile
import threading
import time
import zipfile
from email.message import Message
from email.parser import BytesParser
from email.policy import default as email_default_policy
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, quote, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent
SONGS_DIR = BASE_DIR / "songs"
VIDEOS_DIR = BASE_DIR / "videos"
COVERS_DIR = BASE_DIR / "covers"
CONFIG_PATH = SONGS_DIR / "config.json"
ADMIN_CONFIG_PATH = SONGS_DIR / "admin.json"

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALLOWED_STATIC_ROOTS = ("css", "js")
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
ALLOWED_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi"}
ALLOWED_LYRICS_EXTS = {".lrc", ".txt"}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
AUDIO_MIME_TO_EXT = {
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/m4a": ".m4a",
    "audio/ogg": ".ogg",
    "audio/flac": ".flac",
    "audio/x-flac": ".flac",
    "audio/aac": ".aac",
}
VIDEO_MIME_TO_EXT = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/x-m4v": ".m4v",
    "video/x-matroska": ".mkv",
    "video/x-msvideo": ".avi",
}
VIDEO_EXT_TO_MIME = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
}
IMAGE_MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
MAX_UPLOAD_BYTES = 80 * 1024 * 1024  # 80 MB
MAX_VIDEO_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
DEFAULT_UPLOAD_CHUNK_BYTES = 768 * 1024  # 768 KB (passes default 1 MB Nginx limit)
MAX_UPLOAD_CHUNK_BYTES = 4 * 1024 * 1024  # 4 MB per chunk
UPLOAD_TTL_SECONDS = 2 * 3600
SESSION_TTL_SECONDS = 24 * 3600
SESSION_COOKIE_NAME = "fly_admin_session"

CONFIG_LOCK = threading.Lock()
SESSION_LOCK = threading.Lock()
UPLOAD_LOCK = threading.Lock()
SESSIONS: Dict[str, Tuple[str, float]] = {}  # token -> (username, expires_at)
UPLOAD_SESSIONS: Dict[str, Dict[str, Any]] = {}  # upload_id -> session metadata


def prune_stale_uploads() -> None:
    now = time.time()
    stale: List[Dict[str, Any]] = []
    with UPLOAD_LOCK:
        for uid in list(UPLOAD_SESSIONS.keys()):
            if now - UPLOAD_SESSIONS[uid]["updatedAt"] > UPLOAD_TTL_SECONDS:
                stale.append(UPLOAD_SESSIONS.pop(uid))
    for entry in stale:
        Path(entry["path"]).unlink(missing_ok=True)


def pop_completed_upload(upload_id: str, expected_kind: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not upload_id or not SAFE_ID_RE.match(upload_id):
        return None, "无效的上传会话 ID"
    with UPLOAD_LOCK:
        entry = UPLOAD_SESSIONS.get(upload_id)
        if not entry:
            return None, "上传会话不存在或已过期，请重新上传"
        if entry["kind"] != expected_kind:
            return None, f"上传文件类型不匹配（期望 {expected_kind}）"
        if entry["receivedSize"] != entry["expectedSize"]:
            return None, f"文件尚未上传完整（已接收 {entry['receivedSize']} / {entry['expectedSize']} 字节）"
        if not Path(entry["path"]).is_file():
            UPLOAD_SESSIONS.pop(upload_id, None)
            return None, "上传临时文件已丢失，请重新上传"
        UPLOAD_SESSIONS.pop(upload_id, None)
        return entry, None


def load_admin_config() -> Dict[str, str]:
    default_cfg = {
        "adminPath": "/fly-admin",
        "username": "admin",
        "password": "fly2026",
        "apiToken": "",
    }
    if not ADMIN_CONFIG_PATH.exists():
        return default_cfg
    try:
        with ADMIN_CONFIG_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return default_cfg
    except Exception:
        return default_cfg

    raw_path = str(data.get("adminPath") or "/fly-admin").strip()
    if not raw_path.startswith("/"):
        raw_path = "/" + raw_path
    raw_path = raw_path.rstrip("/") or "/fly-admin"
    return {
        "adminPath": raw_path,
        "username": str(data.get("username") or "admin"),
        "password": str(data.get("password") or "fly2026"),
        "apiToken": str(data.get("apiToken") or "").strip(),
    }


def load_config() -> Dict[str, Any]:
    with CONFIG_LOCK:
        if not CONFIG_PATH.exists():
            return {"siteTitle": "音乐交付试听", "songs": [], "videos": []}
        with CONFIG_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    if not isinstance(data, dict):
        return {"siteTitle": "音乐交付试听", "songs": [], "videos": []}
    data.setdefault("siteTitle", "音乐交付试听")
    data.setdefault("songs", [])
    data.setdefault("videos", [])
    return data


def save_config(data: Dict[str, Any]) -> None:
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = CONFIG_PATH.with_suffix(".json.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with CONFIG_LOCK:
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, CONFIG_PATH)


def find_song(song_id: str) -> Optional[Dict[str, Any]]:
    cfg = load_config()
    for song in cfg.get("songs", []):
        if str(song.get("id", "")) == song_id:
            return song
    return None


def safe_song_file(filename: str) -> Optional[Path]:
    if not filename:
        return None
    target = (SONGS_DIR / filename).resolve()
    if SONGS_DIR.resolve() not in target.parents or not target.is_file():
        return None
    return target


def find_video(video_id: str) -> Optional[Dict[str, Any]]:
    cfg = load_config()
    for video in cfg.get("videos", []):
        if str(video.get("id", "")) == video_id:
            return video
    return None


def safe_video_file(filename: str) -> Optional[Path]:
    if not filename:
        return None
    target = (VIDEOS_DIR / filename).resolve()
    if VIDEOS_DIR.resolve() not in target.parents or not target.is_file():
        return None
    return target


def verify_password(provided: str, stored: str) -> bool:
    if stored.startswith("sha256:"):
        digest = hashlib.sha256(provided.encode("utf-8")).hexdigest()
        return hmac.compare_digest(digest, stored[len("sha256:") :])
    return hmac.compare_digest(provided, stored)


def create_session(username: str) -> str:
    token = secrets.token_urlsafe(32)
    expires = time.time() + SESSION_TTL_SECONDS
    with SESSION_LOCK:
        # Prune expired
        now = time.time()
        expired = [k for k, (_, exp) in SESSIONS.items() if exp < now]
        for k in expired:
            del SESSIONS[k]
        SESSIONS[token] = (username, expires)
    return token


def get_session_user(cookie_header: Optional[str]) -> Optional[str]:
    if not cookie_header:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return None
    morsel = cookie.get(SESSION_COOKIE_NAME)
    if not morsel:
        return None
    token = morsel.value
    with SESSION_LOCK:
        entry = SESSIONS.get(token)
        if not entry:
            return None
        username, expires = entry
        if time.time() > expires:
            del SESSIONS[token]
            return None
        return username


def delete_session(cookie_header: Optional[str]) -> None:
    if not cookie_header:
        return
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return
    morsel = cookie.get(SESSION_COOKIE_NAME)
    if morsel:
        with SESSION_LOCK:
            SESSIONS.pop(morsel.value, None)


def parse_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    norm = value.strip().lower()
    if norm in ("true", "1", "yes", "on"):
        return True
    if norm in ("false", "0", "no", "off", ""):
        return False
    return default


def parse_multipart(content_type: str, body: bytes) -> Tuple[Dict[str, str], Dict[str, Tuple[str, bytes, str]]]:
    """Parse multipart/form-data using stdlib email.parser (Python 3.8–3.14+)."""
    header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    msg = BytesParser(policy=email_default_policy).parsebytes(header_bytes + body)
    fields: Dict[str, str] = {}
    files: Dict[str, Tuple[str, bytes, str]] = {}
    if not msg.is_multipart():
        return fields, files
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            part_ctype = (part.get_content_type() or "").lower()
            files[name] = (filename, payload, part_ctype)
        else:
            charset = part.get_content_charset() or "utf-8"
            fields[name] = payload.decode(charset, errors="replace")
    return fields, files


def parse_multipart_stream(
    content_type: str,
    rfile: Any,
    content_length: int,
    temp_dir: Path,
) -> Tuple[Dict[str, str], Dict[str, Tuple[str, Path, int, str]]]:
    """Stream-parse multipart/form-data to temporary files in O(1) memory."""
    msg_hdr = Message()
    msg_hdr["Content-Type"] = content_type
    boundary_str = msg_hdr.get_param("boundary")
    if not boundary_str:
        raise ValueError("Missing multipart boundary")
    boundary = boundary_str.encode("latin-1")

    temp_dir.mkdir(parents=True, exist_ok=True)
    fields: Dict[str, str] = {}
    files: Dict[str, Tuple[str, Path, int, str]] = {}
    created_paths: List[Path] = []

    remaining = content_length
    buf = bytearray()
    chunk_size = 256 * 1024

    def read_more() -> bool:
        nonlocal remaining
        if remaining <= 0:
            return False
        chunk = rfile.read(min(chunk_size, remaining))
        if not chunk:
            remaining = 0
            return False
        remaining -= len(chunk)
        buf.extend(chunk)
        return True

    def ensure_bytes(n: int) -> bool:
        while len(buf) < n and remaining > 0:
            if not read_more():
                break
        return len(buf) >= n

    try:
        start_marker = b"--" + boundary
        next_delim = b"\r\n--" + boundary

        # Locate opening boundary
        while True:
            idx = buf.find(start_marker)
            if idx != -1:
                del buf[: idx + len(start_marker)]
                break
            if len(buf) > 64 * 1024:
                raise ValueError("Multipart opening boundary not found")
            if not read_more():
                raise ValueError("Unexpected EOF before multipart boundary")

        if not ensure_bytes(2):
            raise ValueError("Truncated multipart boundary")
        if buf.startswith(b"--"):
            # Empty multipart
            while remaining > 0:
                if not read_more():
                    break
            return fields, files
        if buf.startswith(b"\r\n"):
            del buf[:2]
        elif buf.startswith(b"\n"):
            del buf[:1]
        else:
            raise ValueError("Malformed multipart start")

        while True:
            # Read part headers until \r\n\r\n
            hdr_end = -1
            while True:
                hdr_end = buf.find(b"\r\n\r\n")
                if hdr_end != -1:
                    break
                if len(buf) > 64 * 1024:
                    raise ValueError("Multipart part headers too large")
                if not read_more():
                    raise ValueError("Unexpected EOF in multipart headers")

            hdr_bytes = bytes(buf[:hdr_end])
            del buf[: hdr_end + 4]

            part_msg = BytesParser(policy=email_default_policy).parsebytes(hdr_bytes + b"\r\n\r\n")
            name = part_msg.get_param("name", header="content-disposition")
            filename = part_msg.get_filename()
            part_ctype = (part_msg.get_content_type() or "").lower()
            charset = part_msg.get_content_charset() or "utf-8"

            tmp_path: Optional[Path] = None
            fh = None
            file_size = 0
            field_buf = bytearray()

            if filename is not None:
                fd, tmp_name = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=str(temp_dir))
                tmp_path = Path(tmp_name)
                created_paths.append(tmp_path)
                fh = os.fdopen(fd, "wb")

            keep_tail = len(next_delim)
            try:
                while True:
                    pos = buf.find(next_delim)
                    if pos != -1:
                        if pos > 0:
                            if fh is not None:
                                fh.write(memoryview(buf)[:pos])
                                file_size += pos
                            else:
                                field_buf.extend(memoryview(buf)[:pos])
                        del buf[: pos + len(next_delim)]
                        break
                    if len(buf) > keep_tail:
                        flush_len = len(buf) - keep_tail
                        if fh is not None:
                            fh.write(memoryview(buf)[:flush_len])
                            file_size += flush_len
                        else:
                            if len(field_buf) + flush_len > 2 * 1024 * 1024:
                                raise ValueError("Form field too large")
                            field_buf.extend(memoryview(buf)[:flush_len])
                        del buf[:flush_len]
                    if not read_more():
                        raise ValueError("Unexpected EOF in multipart part body")
            finally:
                if fh is not None:
                    fh.close()

            if name:
                if filename is not None and tmp_path is not None:
                    prev = files.get(name)
                    if prev is not None:
                        prev[1].unlink(missing_ok=True)
                    files[name] = (filename, tmp_path, file_size, part_ctype)
                else:
                    fields[name] = field_buf.decode(charset, errors="replace")
            elif tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

            if not ensure_bytes(2):
                break
            if buf.startswith(b"--"):
                while remaining > 0:
                    if not read_more():
                        break
                break
            if buf.startswith(b"\r\n"):
                del buf[:2]
            elif buf.startswith(b"\n"):
                del buf[:1]
            else:
                raise ValueError("Malformed multipart boundary terminator")

        return fields, files
    except Exception:
        for p in created_paths:
            p.unlink(missing_ok=True)
        raise


def cleanup_temp_files(files: Dict[str, Tuple[str, Path, int, str]]) -> None:
    for _, tmp_path, _, _ in files.values():
        tmp_path.unlink(missing_ok=True)


def atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{secrets.token_hex(4)}.tmp")
    try:
        tmp_path.write_bytes(data)
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def build_download_name(raw_download_name: str, title: str, version: str, audio_ext: str) -> str:
    download_name = raw_download_name.strip()
    if download_name:
        download_name = re.sub(r"[\\/\r\n]+", "_", download_name).strip()
        if download_name and not Path(download_name).suffix:
            download_name = f"{download_name}{audio_ext}"
    if not download_name:
        suffix_ver = f"_{version}" if version else ""
        download_name = f"{title}{suffix_ver}{audio_ext}"
    return download_name


def cleanup_unreferenced_files(old_song: Dict[str, Any], songs_list: List[Dict[str, Any]]) -> None:
    still_used_audio = {str(s.get("audioFile", "")) for s in songs_list}
    still_used_lyrics = {str(s.get("lyricsFile", "")) for s in songs_list}
    still_used_cover = {str(s.get("coverFile", "")) for s in songs_list}
    for old_name, used_set in (
        (str(old_song.get("audioFile", "")), still_used_audio),
        (str(old_song.get("lyricsFile", "")), still_used_lyrics),
        (str(old_song.get("coverFile", "")), still_used_cover),
    ):
        if old_name and old_name not in used_set:
            p = safe_song_file(old_name)
            if p:
                p.unlink(missing_ok=True)


def cleanup_unreferenced_video_files(old_video: Dict[str, Any], videos_list: List[Dict[str, Any]]) -> None:
    still_used_video = {str(v.get("videoFile", "")) for v in videos_list}
    still_used_cover = {str(v.get("coverFile", "")) for v in videos_list}
    for old_name, used_set in (
        (str(old_video.get("videoFile", "")), still_used_video),
        (str(old_video.get("coverFile", "")), still_used_cover),
    ):
        if old_name and old_name not in used_set:
            p = safe_video_file(old_name)
            if p:
                p.unlink(missing_ok=True)


def generate_unique_id(existing_ids: set[str], prefix: str = "song") -> str:
    stamp = dt.datetime.now().strftime("%Y%m%d")
    for _ in range(50):
        candidate = f"{prefix}-{stamp}-{secrets.token_hex(2)}"
        if candidate not in existing_ids:
            return candidate
    return f"{prefix}-{stamp}-{secrets.token_hex(4)}"


def serialize_video(
    v: Dict[str, Any],
    include_admin_fields: bool = False,
    base_url: str = "",
) -> Dict[str, Any]:
    vid = str(v.get("id", ""))
    allow_dl = bool(v.get("allowDownload", False))
    encoded_id = quote(vid, safe="")
    share_path = f"/mv?id={encoded_id}"
    cover_name = str(v.get("coverFile", ""))
    has_cover = bool(cover_name and safe_video_file(cover_name))
    video_path = safe_video_file(str(v.get("videoFile", "")))
    file_size = video_path.stat().st_size if video_path else 0
    obj: Dict[str, Any] = {
        "id": vid,
        "title": v.get("title", "未命名视频"),
        "version": v.get("version", ""),
        "subtitle": v.get("subtitle", ""),
        "allowDownload": allow_dl,
        "createdAt": v.get("createdAt", ""),
        "streamUrl": f"/api/videos/stream/{encoded_id}",
        "coverUrl": f"/api/videos/cover/{encoded_id}" if has_cover else None,
        "hasCover": has_cover,
        "downloadUrl": f"/api/videos/download/{encoded_id}" if allow_dl else None,
        "sharePath": share_path,
        "fileSize": file_size,
    }
    if base_url:
        obj["shareUrl"] = f"{base_url.rstrip('/')}{share_path}"
    if include_admin_fields:
        obj["videoFile"] = v.get("videoFile", "")
        obj["coverFile"] = cover_name
        obj["downloadName"] = v.get("downloadName", "")
    return obj


def serialize_song(
    s: Dict[str, Any],
    include_admin_fields: bool = False,
    base_url: str = "",
) -> Dict[str, Any]:
    sid = str(s.get("id", ""))
    allow_dl = bool(s.get("allowDownload", False))
    encoded_id = quote(sid, safe="")
    share_path = f"/?id={encoded_id}"
    obj: Dict[str, Any] = {
        "id": sid,
        "title": s.get("title", "未命名歌曲"),
        "version": s.get("version", ""),
        "subtitle": s.get("subtitle", ""),
        "allowDownload": allow_dl,
        "createdAt": s.get("createdAt", ""),
        "streamUrl": f"/api/stream/{encoded_id}",
        "lyricsUrl": f"/api/lyrics/{encoded_id}",
        "coverUrl": f"/api/cover/{encoded_id}",
        "downloadUrl": f"/api/download/{encoded_id}" if allow_dl else None,
        "sharePath": share_path,
    }
    if base_url:
        obj["shareUrl"] = f"{base_url.rstrip('/')}{share_path}"
    if include_admin_fields:
        obj["audioFile"] = s.get("audioFile", "")
        obj["lyricsFile"] = s.get("lyricsFile", "")
        obj["coverFile"] = s.get("coverFile", "")
        obj["downloadName"] = s.get("downloadName", "")
        obj["adminDownloadUrl"] = f"/api/admin/songs/{encoded_id}/download"
    return obj


def build_attachment_disposition(filename: str, fallback: str) -> str:
    clean_name = re.sub(r'[\\/\r\n"]+', "_", filename).strip() or fallback
    ascii_candidate = re.sub(r"[^\x20-\x7e]", "_", clean_name)
    ascii_fallback = ascii_candidate if Path(ascii_candidate).stem.strip("_") else fallback
    encoded = quote(clean_name, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded}'


class MusicDeliveryHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        try:
            super().log_message(format, *args)
        except OSError:
            pass

    def send_json(self, status: int, payload: Dict[str, Any], extra_headers: Optional[Dict[str, str]] = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_text(self, status: int, text: str, content_type: str = "text/plain; charset=utf-8") -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_attachment(
        self,
        data: bytes,
        filename: str,
        fallback_filename: str,
        content_type: str,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Disposition", build_attachment_disposition(filename, fallback_filename))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def read_body(self, max_bytes: int = 1024 * 1024) -> Optional[bytes]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return None
        if length < 0 or length > max_bytes:
            self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": f"请求体过大（上限 {max_bytes // (1024 * 1024)} MB）"})
            return None
        return self.rfile.read(length) if length > 0 else b""

    def read_multipart_stream(
        self, max_bytes: int, temp_dir: Path
    ) -> Optional[Tuple[Dict[str, str], Dict[str, Tuple[str, Path, int, str]]]]:
        ctype = self.headers.get("Content-Type", "")
        if not ctype.lower().startswith("multipart/form-data"):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请使用 multipart/form-data 上传"})
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return None
        if length < 0 or length > max_bytes:
            self.send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": f"请求体过大（上限 {max_bytes // (1024 * 1024)} MB）"},
            )
            return None
        try:
            return parse_multipart_stream(ctype, self.rfile, length, temp_dir)
        except Exception:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "multipart/form-data 请求体解析失败"})
            return None

    def get_request_base_url(self) -> str:
        host = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").strip()
        if not host:
            return ""
        proto = (self.headers.get("X-Forwarded-Proto") or "http").split(",", 1)[0].strip() or "http"
        return f"{proto}://{host}"

    def authenticate_admin(self) -> Optional[str]:
        """Authenticate via Cookie session, Bearer/X-API-Key token, or HTTP Basic Auth."""
        # 1. Cookie session
        user = get_session_user(self.headers.get("Cookie"))
        if user:
            return user

        admin_cfg = load_admin_config()
        configured_token = admin_cfg.get("apiToken", "")
        auth_header = (self.headers.get("Authorization") or "").strip()

        # 2. X-API-Key header
        api_key = (self.headers.get("X-API-Key") or "").strip()
        if api_key and configured_token and verify_password(api_key, configured_token):
            return admin_cfg["username"]

        # 3. Authorization: Bearer <token>
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if token and configured_token and verify_password(token, configured_token):
                return admin_cfg["username"]

        # 4. Authorization: Basic <base64(username:password)>
        if auth_header.lower().startswith("basic "):
            encoded = auth_header[6:].strip()
            try:
                decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
                if ":" in decoded:
                    username, password = decoded.split(":", 1)
                    if hmac.compare_digest(username, admin_cfg["username"]) and verify_password(
                        password, admin_cfg["password"]
                    ):
                        return username
            except Exception:
                return None

        return None

    def require_admin(self) -> Optional[str]:
        user = self.authenticate_admin()
        if not user:
            self.send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "未授权：请登录管理后台，或提供有效的 Basic Auth / Bearer Token / X-API-Key"},
            )
            return None
        return user

    def serve_audio(
        self,
        file_path: Path,
        as_attachment: bool,
        download_name: str = "",
        extra_headers: Optional[Dict[str, str]] = None,
        default_mime: str = "audio/mpeg",
        head_only: bool = False,
    ) -> None:
        file_size = file_path.stat().st_size
        ext = file_path.suffix.lower()
        mime_type = VIDEO_EXT_TO_MIME.get(ext) or mimetypes.guess_type(str(file_path))[0] or default_mime

        start = 0
        end = file_size - 1
        status = HTTPStatus.OK

        range_header = self.headers.get("Range")
        if range_header and not as_attachment:
            m = RANGE_RE.match(range_header.strip())
            if m:
                start_str, end_str = m.groups()
                if start_str:
                    start = int(start_str)
                    end = int(end_str) if end_str else file_size - 1
                elif end_str:
                    suffix = int(end_str)
                    if suffix <= 0:
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self.send_header("Content-Range", f"bytes */{file_size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    start = max(0, file_size - suffix)
                    end = file_size - 1
                if start >= file_size or start > end:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                end = min(end, file_size - 1)
                status = HTTPStatus.PARTIAL_CONTENT

        content_length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", mime_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(content_length))
        self.send_header("Cache-Control", "no-store")

        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")

        if as_attachment:
            fname = download_name or file_path.name
            self.send_header(
                "Content-Disposition",
                build_attachment_disposition(fname, file_path.name),
            )
        else:
            self.send_header("Content-Disposition", "inline")

        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)

        self.end_headers()
        if head_only:
            return

        chunk_size = 64 * 1024
        with file_path.open("rb") as fh:
            fh.seek(start)
            remaining = content_length
            while remaining > 0:
                chunk = fh.read(min(chunk_size, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)

    def serve_file(self, target: Path) -> None:
        if not target.is_file():
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "File not found"})
            return
        mime_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if mime_type.startswith("text/") or mime_type in ("application/javascript", "application/json"):
            mime_type = f"{mime_type}; charset=utf-8"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def serve_static(self, rel_path: str) -> None:
        admin_cfg = load_admin_config()
        norm_path = rel_path.rstrip("/") or "/"

        # Secret admin entry route
        if norm_path == admin_cfg["adminPath"]:
            self.serve_file(BASE_DIR / "admin.html")
            return

        if rel_path in ("", "/"):
            self.serve_file(BASE_DIR / "index.html")
            return

        if norm_path in ("/menu", "/menu.html"):
            self.serve_file(BASE_DIR / "menu.html")
            return

        if norm_path in ("/mv", "/mv.html"):
            self.serve_file(BASE_DIR / "mv.html")
            return

        clean = rel_path.lstrip("/")
        first_seg = clean.split("/", 1)[0]
        if first_seg in ("songs", "videos"):
            self.send_json(HTTPStatus.FORBIDDEN, {"error": f"Direct access to {first_seg} directory is disabled."})
            return
        # Block direct guessing of /admin.html
        if clean == "admin.html":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        if clean != "index.html" and first_seg not in ALLOWED_STATIC_ROOTS:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        target = (BASE_DIR / clean).resolve()
        if BASE_DIR.resolve() not in target.parents and target != (BASE_DIR / "index.html").resolve():
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
            return
        self.serve_file(target)

    # ---------------- HEAD ----------------
    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/videos/stream/"):
            video_id = path[len("/api/videos/stream/") :].strip("/")
            video = find_video(video_id)
            if not video:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            video_path = safe_video_file(str(video.get("videoFile", "")))
            if not video_path:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.serve_audio(video_path, as_attachment=False, default_mime="video/mp4", head_only=True)
            return

        if path.startswith("/api/stream/"):
            song_id = path[len("/api/stream/") :].strip("/")
            song = find_song(song_id)
            if not song:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            audio_path = safe_song_file(str(song.get("audioFile", "")))
            if not audio_path:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.serve_audio(audio_path, as_attachment=False, head_only=True)
            return

        self.send_response(HTTPStatus.NOT_FOUND)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---------------- GET ----------------
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        # Public: GET /api/songs (?id=xxx or ?ids=a,b)
        if path == "/api/songs":
            cfg = load_config()
            all_songs: List[Dict[str, Any]] = cfg.get("songs", [])

            filter_ids: Optional[List[str]] = None
            if "id" in query and query["id"]:
                filter_ids = [v.strip() for v in query["id"] if v.strip()]
            elif "ids" in query and query["ids"]:
                filter_ids = [v.strip() for chunk in query["ids"] for v in chunk.split(",") if v.strip()]

            if filter_ids is not None:
                by_id = {str(s.get("id", "")): s for s in all_songs}
                selected = [by_id[i] for i in filter_ids if i in by_id]
            else:
                selected = sorted(all_songs, key=lambda s: str(s.get("createdAt", "")), reverse=True)

            self.send_json(
                HTTPStatus.OK,
                {
                    "siteTitle": cfg.get("siteTitle", "音乐交付试听"),
                    "songs": [serialize_song(s, include_admin_fields=False) for s in selected],
                },
            )
            return

        # Public: GET /api/stream/<songId>
        if path.startswith("/api/stream/"):
            song_id = path[len("/api/stream/") :].strip("/")
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Song not found"})
                return
            audio_path = safe_song_file(str(song.get("audioFile", "")))
            if not audio_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Audio file missing"})
                return
            self.serve_audio(audio_path, as_attachment=False)
            return

        # Public: GET /api/lyrics/<songId>
        if path.startswith("/api/lyrics/"):
            song_id = path[len("/api/lyrics/") :].strip("/")
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Song not found"})
                return
            lyrics_path = safe_song_file(str(song.get("lyricsFile", "")))
            if not lyrics_path:
                self.send_text(HTTPStatus.OK, "")
                return
            self.send_text(HTTPStatus.OK, lyrics_path.read_text(encoding="utf-8"))
            return

        # Public: GET /api/cover/<songId> (custom song cover or random from covers/ library)
        if path.startswith("/api/cover/"):
            song_id = path[len("/api/cover/") :].strip("/")
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Song not found"})
                return
            cover_path = safe_song_file(str(song.get("coverFile", "")))
            if not cover_path and COVERS_DIR.is_dir():
                candidates = [
                    p
                    for p in COVERS_DIR.iterdir()
                    if p.is_file() and p.suffix.lower() in ALLOWED_IMAGE_EXTS
                ]
                if candidates:
                    cover_path = random.choice(candidates)
            if not cover_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No cover image available"})
                return
            mime_type = mimetypes.guess_type(str(cover_path))[0] or "image/jpeg"
            data = cover_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        # Public: GET /api/download/<songId> (Server-enforced download permission)
        if path.startswith("/api/download/"):
            song_id = path[len("/api/download/") :].strip("/")
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Song not found"})
                return
            if not bool(song.get("allowDownload", False)):
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "该歌曲暂未开放下载权限"})
                return
            audio_path = safe_song_file(str(song.get("audioFile", "")))
            if not audio_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Audio file missing"})
                return
            dl_name = str(song.get("downloadName") or f"{song.get('title', song_id)}.mp3")
            self.serve_audio(audio_path, as_attachment=True, download_name=dl_name)
            return

        # Public: GET /api/videos (?id=xxx or ?ids=a,b)
        if path == "/api/videos":
            cfg = load_config()
            all_videos: List[Dict[str, Any]] = cfg.get("videos", [])

            filter_ids: Optional[List[str]] = None
            if "id" in query and query["id"]:
                filter_ids = [v.strip() for v in query["id"] if v.strip()]
            elif "ids" in query and query["ids"]:
                filter_ids = [v.strip() for chunk in query["ids"] for v in chunk.split(",") if v.strip()]

            if filter_ids is not None:
                by_id = {str(v.get("id", "")): v for v in all_videos}
                selected_videos = [by_id[i] for i in filter_ids if i in by_id]
            else:
                selected_videos = sorted(all_videos, key=lambda v: str(v.get("createdAt", "")), reverse=True)

            self.send_json(
                HTTPStatus.OK,
                {
                    "siteTitle": cfg.get("siteTitle", "音乐交付试听"),
                    "videos": [serialize_video(v, include_admin_fields=False) for v in selected_videos],
                },
            )
            return

        # Public: GET /api/videos/stream/<videoId>
        if path.startswith("/api/videos/stream/"):
            video_id = path[len("/api/videos/stream/") :].strip("/")
            video = find_video(video_id)
            if not video:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Video not found"})
                return
            video_path = safe_video_file(str(video.get("videoFile", "")))
            if not video_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Video file missing"})
                return
            self.serve_audio(video_path, as_attachment=False, default_mime="video/mp4")
            return

        # Public: GET /api/videos/cover/<videoId>
        if path.startswith("/api/videos/cover/"):
            video_id = path[len("/api/videos/cover/") :].strip("/")
            video = find_video(video_id)
            if not video:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Video not found"})
                return
            cover_path = safe_video_file(str(video.get("coverFile", "")))
            if not cover_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No cover image available"})
                return
            mime_type = mimetypes.guess_type(str(cover_path))[0] or "image/jpeg"
            data = cover_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        # Public: GET /api/videos/download/<videoId> (Server-enforced download permission)
        if path.startswith("/api/videos/download/"):
            video_id = path[len("/api/videos/download/") :].strip("/")
            video = find_video(video_id)
            if not video:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Video not found"})
                return
            if not bool(video.get("allowDownload", False)):
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "该视频暂未开放下载权限"})
                return
            video_path = safe_video_file(str(video.get("videoFile", "")))
            if not video_path:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Video file missing"})
                return
            dl_name = str(video.get("downloadName") or f"{video.get('title', video_id)}{video_path.suffix or '.mp4'}")
            self.serve_audio(video_path, as_attachment=True, download_name=dl_name, default_mime="video/mp4")
            return

        # Admin: GET /api/admin/me
        if path == "/api/admin/me":
            user = self.authenticate_admin()
            self.send_json(HTTPStatus.OK, {"authenticated": bool(user), "username": user or ""})
            return

        # Admin: GET /api/admin/songs
        if path == "/api/admin/songs":
            if not self.require_admin():
                return
            cfg = load_config()
            base_url = self.get_request_base_url()
            songs = sorted(cfg.get("songs", []), key=lambda s: str(s.get("createdAt", "")), reverse=True)
            self.send_json(
                HTTPStatus.OK,
                {
                    "siteTitle": cfg.get("siteTitle", "音乐交付试听"),
                    "songs": [serialize_song(s, include_admin_fields=True, base_url=base_url) for s in songs],
                },
            )
            return

        # Admin: GET /api/admin/songs/<songId>/download (?type=bundle|audio|lyrics|json&includeCover=false)
        if path.startswith("/api/admin/songs/") and path.endswith("/download"):
            if not self.require_admin():
                return
            song_id = path[len("/api/admin/songs/") : -len("/download")].strip("/")
            if not song_id or "/" in song_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的歌曲 ID"})
                return
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "歌曲不存在"})
                return

            dl_type = (query.get("type", ["bundle"])[0] or "bundle").strip().lower()
            include_cover = parse_bool(query.get("includeCover", ["false"])[0], default=False)

            audio_path = safe_song_file(str(song.get("audioFile", "")))
            lyrics_path = safe_song_file(str(song.get("lyricsFile", "")))
            cover_path = safe_song_file(str(song.get("coverFile", "")))

            title = str(song.get("title") or "未命名歌曲")
            audio_ext = audio_path.suffix if audio_path else ".mp3"
            raw_dl_name = str(song.get("downloadName") or f"{title}{audio_ext}")
            audio_dl_name = re.sub(r'[\\/\r\n"]+', "_", raw_dl_name).strip() or f"{song_id}{audio_ext}"
            base_stem = Path(audio_dl_name).stem or song_id
            song_meta_headers = {
                "X-Song-Id": song_id,
                "X-Song-Title": quote(title, safe=""),
            }

            if dl_type in ("json", "info"):
                base_url = self.get_request_base_url()
                encoded_id = quote(song_id, safe="")
                dl_base = f"{base_url.rstrip('/')}/api/admin/songs/{encoded_id}/download" if base_url else f"/api/admin/songs/{encoded_id}/download"
                lyrics_text = lyrics_path.read_text(encoding="utf-8") if lyrics_path else ""
                self.send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "id": song_id,
                        "title": title,
                        "version": str(song.get("version", "")),
                        "subtitle": str(song.get("subtitle", "")),
                        "lyricsText": lyrics_text,
                        "hasAudio": audio_path is not None,
                        "hasLyrics": lyrics_path is not None,
                        "hasCover": cover_path is not None,
                        "bundleDownloadUrl": f"{dl_base}?type=bundle",
                        "audioDownloadUrl": f"{dl_base}?type=audio" if audio_path else None,
                        "lyricsDownloadUrl": f"{dl_base}?type=lyrics" if lyrics_path else None,
                        "song": serialize_song(song, include_admin_fields=True, base_url=base_url),
                    },
                )
                return

            if dl_type in ("audio", "mp3"):
                if not audio_path:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "音频文件不存在"})
                    return
                self.serve_audio(
                    audio_path,
                    as_attachment=True,
                    download_name=audio_dl_name,
                    extra_headers=song_meta_headers,
                )
                return

            if dl_type == "lyrics":
                if not lyrics_path:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "该歌曲暂无歌词文件"})
                    return
                lyrics_dl_name = f"{base_stem}{lyrics_path.suffix}"
                self.send_attachment(
                    lyrics_path.read_bytes(),
                    filename=lyrics_dl_name,
                    fallback_filename=f"{song_id}{lyrics_path.suffix}",
                    content_type="text/plain; charset=utf-8",
                    extra_headers=song_meta_headers,
                )
                return

            if dl_type in ("bundle", "zip"):
                if not audio_path and not lyrics_path:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "音频和歌词文件均不存在"})
                    return
                buf = io.BytesIO()
                included: List[str] = []
                meta_payload: Dict[str, Any] = {
                    "id": song_id,
                    "title": title,
                    "version": str(song.get("version", "")),
                    "subtitle": str(song.get("subtitle", "")),
                    "downloadName": audio_dl_name,
                    "allowDownload": bool(song.get("allowDownload", False)),
                    "createdAt": str(song.get("createdAt", "")),
                    "audioFile": audio_dl_name if audio_path else "",
                    "lyricsFile": f"{base_stem}{lyrics_path.suffix}" if lyrics_path else "",
                    "coverFile": f"{base_stem}-cover{cover_path.suffix}" if (include_cover and cover_path) else "",
                }
                with zipfile.ZipFile(buf, mode="w") as zf:
                    if audio_path:
                        zf.write(audio_path, arcname=audio_dl_name, compress_type=zipfile.ZIP_STORED)
                        included.append("audio")
                    if lyrics_path:
                        zf.write(
                            lyrics_path,
                            arcname=f"{base_stem}{lyrics_path.suffix}",
                            compress_type=zipfile.ZIP_DEFLATED,
                        )
                        included.append("lyrics")
                    if include_cover and cover_path:
                        zf.write(
                            cover_path,
                            arcname=f"{base_stem}-cover{cover_path.suffix}",
                            compress_type=zipfile.ZIP_STORED,
                        )
                        included.append("cover")
                    zf.writestr(
                        "metadata.json",
                        json.dumps(meta_payload, ensure_ascii=False, indent=2) + "\n",
                        compress_type=zipfile.ZIP_DEFLATED,
                    )
                    included.append("metadata")
                zip_bytes = buf.getvalue()
                self.send_attachment(
                    zip_bytes,
                    filename=f"{base_stem}.zip",
                    fallback_filename=f"{song_id}.zip",
                    content_type="application/zip",
                    extra_headers={
                        **song_meta_headers,
                        "X-Included-Files": ",".join(included),
                    },
                )
                return

            self.send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "不支持的 type 参数，可选值：bundle(默认)、audio、lyrics、json"},
            )
            return

        # Admin: GET /api/admin/songs/<songId> (single song detail + lyrics text)
        if path.startswith("/api/admin/songs/"):
            if not self.require_admin():
                return
            song_id = path[len("/api/admin/songs/") :].strip("/")
            if not song_id or "/" in song_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的歌曲 ID"})
                return
            song = find_song(song_id)
            if not song:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "歌曲不存在"})
                return
            audio_path = safe_song_file(str(song.get("audioFile", "")))
            lyrics_path = safe_song_file(str(song.get("lyricsFile", "")))
            cover_path = safe_song_file(str(song.get("coverFile", "")))
            lyrics_text = lyrics_path.read_text(encoding="utf-8", errors="replace") if lyrics_path else ""
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "song": serialize_song(song, include_admin_fields=True, base_url=self.get_request_base_url()),
                    "lyricsText": lyrics_text,
                    "hasAudio": audio_path is not None,
                    "hasLyrics": lyrics_path is not None,
                    "hasCover": cover_path is not None,
                },
            )
            return

        # Admin: GET /api/admin/videos
        if path == "/api/admin/videos":
            if not self.require_admin():
                return
            cfg = load_config()
            base_url = self.get_request_base_url()
            videos = sorted(cfg.get("videos", []), key=lambda v: str(v.get("createdAt", "")), reverse=True)
            self.send_json(
                HTTPStatus.OK,
                {
                    "siteTitle": cfg.get("siteTitle", "音乐交付试听"),
                    "videos": [serialize_video(v, include_admin_fields=True, base_url=base_url) for v in videos],
                },
            )
            return

        # Admin: GET /api/admin/videos/<videoId>
        if path.startswith("/api/admin/videos/"):
            if not self.require_admin():
                return
            video_id = path[len("/api/admin/videos/") :].strip("/")
            if not video_id or "/" in video_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的视频 ID"})
                return
            video = find_video(video_id)
            if not video:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "视频不存在"})
                return
            video_path = safe_video_file(str(video.get("videoFile", "")))
            cover_path = safe_video_file(str(video.get("coverFile", "")))
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "video": serialize_video(video, include_admin_fields=True, base_url=self.get_request_base_url()),
                    "hasVideo": video_path is not None,
                    "hasCover": cover_path is not None,
                },
            )
            return

        self.serve_static(path)

    # ---------------- POST ----------------
    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        # Admin login
        if path == "/api/admin/login":
            raw = self.read_body(16 * 1024)
            if raw is None:
                return
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                return
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            admin_cfg = load_admin_config()
            if hmac.compare_digest(username, admin_cfg["username"]) and verify_password(password, admin_cfg["password"]):
                token = create_session(username)
                cookie_val = f"{SESSION_COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={SESSION_TTL_SECONDS}"
                self.send_json(
                    HTTPStatus.OK,
                    {"ok": True, "username": username},
                    extra_headers={"Set-Cookie": cookie_val},
                )
            else:
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "账号或密码错误"})
            return

        # Admin logout
        if path == "/api/admin/logout":
            delete_session(self.headers.get("Cookie"))
            cookie_val = f"{SESSION_COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            self.send_json(HTTPStatus.OK, {"ok": True}, extra_headers={"Set-Cookie": cookie_val})
            return

        # Admin upload new song (multipart/form-data)
        if path in ("/api/admin/songs", "/api/admin/songs/upload"):
            if not self.require_admin():
                return
            ctype = self.headers.get("Content-Type", "")
            if not ctype.lower().startswith("multipart/form-data"):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请使用 multipart/form-data 上传"})
                return
            raw = self.read_body(MAX_UPLOAD_BYTES)
            if raw is None:
                return
            try:
                fields, files = parse_multipart(ctype, raw)
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "multipart/form-data 请求体解析失败"})
                return

            title = fields.get("title", "").strip()
            if not title:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写歌名 (title)"})
                return

            if "audioFile" not in files or not files["audioFile"][1]:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请上传音频文件 (audioFile)"})
                return

            orig_audio_name, audio_bytes, audio_ctype = files["audioFile"]
            audio_ext = Path(orig_audio_name).suffix.lower() or AUDIO_MIME_TO_EXT.get(audio_ctype, ".mp3")
            if audio_ext not in ALLOWED_AUDIO_EXTS:
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"不支持的音频格式: {audio_ext}（支持: {', '.join(sorted(ALLOWED_AUDIO_EXTS))}）"},
                )
                return

            # Validate optional lyricsFile before writing anything
            lyrics_mode = "none"
            lrc_ext = ""
            lrc_bytes = b""
            lyrics_text = ""
            if "lyricsFile" in files and files["lyricsFile"][1]:
                orig_lrc_name, lrc_bytes, _ = files["lyricsFile"]
                lrc_ext = Path(orig_lrc_name).suffix.lower() or ".txt"
                if lrc_ext not in ALLOWED_LYRICS_EXTS:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"不支持的歌词文件格式: {lrc_ext}（支持: {', '.join(sorted(ALLOWED_LYRICS_EXTS))}）"},
                    )
                    return
                lyrics_mode = "file"
            else:
                lyrics_text = fields.get("lyricsText", "").strip()
                if lyrics_text:
                    has_lrc = bool(re.search(r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]", lyrics_text))
                    lrc_ext = ".lrc" if has_lrc else ".txt"
                    lyrics_mode = "text"

            # Validate optional coverFile before writing anything
            has_cover = False
            cover_ext = ""
            cover_bytes = b""
            if "coverFile" in files and files["coverFile"][1]:
                orig_cover_name, cover_bytes, cover_ctype = files["coverFile"]
                cover_ext = Path(orig_cover_name).suffix.lower() or IMAGE_MIME_TO_EXT.get(cover_ctype, "")
                if cover_ext not in ALLOWED_IMAGE_EXTS:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"不支持的封面图片格式: {cover_ext or cover_ctype}（支持: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}）"},
                    )
                    return
                has_cover = True

            # Validate optional createdAt
            created_at_input = fields.get("createdAt", "").strip()
            if created_at_input:
                try:
                    dt.datetime.fromisoformat(created_at_input)
                except ValueError:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "createdAt 格式错误，请使用 ISO 8601 格式（例如 2026-12-08T22:00:00+08:00）"},
                    )
                    return
                created_at = created_at_input
            else:
                created_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")

            cfg = load_config()
            songs_list: List[Dict[str, Any]] = cfg.get("songs", [])
            existing_ids = {str(s.get("id", "")) for s in songs_list}
            overwrite = parse_bool(fields.get("overwrite"), default=False)
            replaced_song: Optional[Dict[str, Any]] = None
            replaced_idx: Optional[int] = None

            custom_id = fields.get("id", "").strip()
            if custom_id:
                if not SAFE_ID_RE.match(custom_id):
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "歌曲 ID 仅支持字母、数字、短横线和下划线（最多 64 位）"})
                    return
                if custom_id in existing_ids:
                    if not overwrite:
                        self.send_json(
                            HTTPStatus.CONFLICT,
                            {"error": f"歌曲 ID '{custom_id}' 已存在，请更换、留空自动生成或传入 overwrite=true 覆盖"},
                        )
                        return
                    for idx, s in enumerate(songs_list):
                        if str(s.get("id", "")) == custom_id:
                            replaced_song = s
                            replaced_idx = idx
                            break
                song_id = custom_id
            else:
                song_id = generate_unique_id(existing_ids)

            version = fields.get("version", "").strip()
            subtitle = fields.get("subtitle", "").strip()
            allow_download = parse_bool(fields.get("allowDownload"), default=False)

            # Determine download filename (sanitize path separators and ensure extension)
            download_name = build_download_name(fields.get("downloadName", ""), title, version, audio_ext)

            # All validations passed — write files to disk atomically
            SONGS_DIR.mkdir(parents=True, exist_ok=True)
            saved_audio_name = f"{song_id}{audio_ext}"
            atomic_write_bytes(SONGS_DIR / saved_audio_name, audio_bytes)

            saved_lyrics_name = ""
            if lyrics_mode == "file":
                saved_lyrics_name = f"{song_id}{lrc_ext}"
                atomic_write_bytes(SONGS_DIR / saved_lyrics_name, lrc_bytes)
            elif lyrics_mode == "text":
                saved_lyrics_name = f"{song_id}{lrc_ext}"
                atomic_write_bytes(SONGS_DIR / saved_lyrics_name, (lyrics_text + "\n").encode("utf-8"))

            saved_cover_name = ""
            if has_cover:
                saved_cover_name = f"{song_id}-cover{cover_ext}"
                atomic_write_bytes(SONGS_DIR / saved_cover_name, cover_bytes)

            new_song = {
                "id": song_id,
                "title": title,
                "version": version,
                "subtitle": subtitle,
                "audioFile": saved_audio_name,
                "lyricsFile": saved_lyrics_name,
                "coverFile": saved_cover_name,
                "downloadName": download_name,
                "allowDownload": allow_download,
                "createdAt": created_at,
            }

            if replaced_idx is not None:
                songs_list[replaced_idx] = new_song
            else:
                songs_list.append(new_song)
            cfg["songs"] = songs_list
            save_config(cfg)

            # Clean up old unreferenced files when overwriting an existing song
            if replaced_song is not None:
                cleanup_unreferenced_files(replaced_song, songs_list)

            status_code = HTTPStatus.OK if replaced_song is not None else HTTPStatus.CREATED
            self.send_json(
                status_code,
                {
                    "ok": True,
                    "overwritten": replaced_song is not None,
                    "song": serialize_song(
                        new_song,
                        include_admin_fields=True,
                        base_url=self.get_request_base_url(),
                    ),
                },
            )
            return

        # Admin chunked upload: init
        if path == "/api/admin/uploads/init":
            if not self.require_admin():
                return
            prune_stale_uploads()
            raw = self.read_body(32 * 1024)
            if raw is None:
                return
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("not an object")
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                return

            kind = str(body.get("kind") or "video").strip().lower()
            if kind not in ("video", "cover"):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "不支持的上传类型 (kind)"})
                return

            filename = str(body.get("filename") or "").strip()
            mime_type = str(body.get("mimeType") or "").strip().lower()
            try:
                expected_size = int(body.get("size", 0))
            except (TypeError, ValueError):
                expected_size = 0

            max_allowed = MAX_VIDEO_UPLOAD_BYTES if kind == "video" else MAX_UPLOAD_BYTES
            if expected_size <= 0 or expected_size > max_allowed:
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"文件大小无效或超出上限（上限 {max_allowed // (1024 * 1024)} MB）"},
                )
                return

            if kind == "video":
                ext = Path(filename).suffix.lower() or VIDEO_MIME_TO_EXT.get(mime_type, ".mp4")
                if ext not in ALLOWED_VIDEO_EXTS:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"不支持的视频格式: {ext}（支持: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}）"},
                    )
                    return
            else:
                ext = Path(filename).suffix.lower() or IMAGE_MIME_TO_EXT.get(mime_type, "")
                if ext not in ALLOWED_IMAGE_EXTS:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"不支持的封面图片格式: {ext or mime_type}（支持: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}）"},
                    )
                    return

            VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
            upload_id = secrets.token_hex(16)
            fd, tmp_name = tempfile.mkstemp(prefix=".chunk-", suffix=".tmp", dir=str(VIDEOS_DIR))
            os.close(fd)
            now = time.time()
            with UPLOAD_LOCK:
                UPLOAD_SESSIONS[upload_id] = {
                    "id": upload_id,
                    "kind": kind,
                    "filename": filename,
                    "ext": ext,
                    "expectedSize": expected_size,
                    "receivedSize": 0,
                    "path": tmp_name,
                    "createdAt": now,
                    "updatedAt": now,
                }
            self.send_json(
                HTTPStatus.CREATED,
                {
                    "ok": True,
                    "uploadId": upload_id,
                    "chunkSize": DEFAULT_UPLOAD_CHUNK_BYTES,
                },
            )
            return

        # Admin chunked upload: append chunk
        if path.startswith("/api/admin/uploads/") and path.endswith("/chunk"):
            if not self.require_admin():
                return
            upload_id = path[len("/api/admin/uploads/") : -len("/chunk")].strip("/")
            if not upload_id or "/" in upload_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的上传 ID"})
                return
            query = parse_qs(parsed.query)
            try:
                offset = int(query.get("offset", ["-1"])[0])
            except ValueError:
                offset = -1
            chunk_data = self.read_body(MAX_UPLOAD_CHUNK_BYTES)
            if chunk_data is None:
                return
            if not chunk_data:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "分片数据不能为空"})
                return

            with UPLOAD_LOCK:
                entry = UPLOAD_SESSIONS.get(upload_id)
                if not entry:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "上传会话不存在或已过期"})
                    return
                if offset != entry["receivedSize"]:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {
                            "error": f"分片偏移不一致（期望 {entry['receivedSize']}，收到 {offset}）",
                            "receivedSize": entry["receivedSize"],
                        },
                    )
                    return
                if entry["receivedSize"] + len(chunk_data) > entry["expectedSize"]:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "分片数据超出声明的文件大小"})
                    return
                try:
                    with open(entry["path"], "ab") as fh:
                        fh.write(chunk_data)
                except Exception:
                    self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "写入分片失败"})
                    return
                entry["receivedSize"] += len(chunk_data)
                entry["updatedAt"] = time.time()
                received = entry["receivedSize"]
                expected = entry["expectedSize"]

            self.send_json(
                HTTPStatus.OK,
                {"ok": True, "receivedSize": received, "expectedSize": expected},
            )
            return

        # Admin upload new video MV (JSON via chunked uploads, or direct multipart/form-data)
        if path in ("/api/admin/videos", "/api/admin/videos/upload"):
            if not self.require_admin():
                return
            ctype = self.headers.get("Content-Type", "")
            if ctype.lower().startswith("application/json"):
                raw = self.read_body(128 * 1024)
                if raw is None:
                    return
                try:
                    body = json.loads(raw.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ValueError("not an object")
                except Exception:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                    return

                video_upload_id = str(body.get("videoUploadId") or "").strip()
                cover_upload_id = str(body.get("coverUploadId") or "").strip()
                consumed_paths: List[Path] = []
                try:
                    title = str(body.get("title") or "").strip()
                    if not title:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写 MV 标题 (title)"})
                        return

                    video_entry, err = pop_completed_upload(video_upload_id, "video")
                    if err or video_entry is None:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": err or "请先上传视频文件"})
                        return
                    video_tmp_path = Path(video_entry["path"])
                    consumed_paths.append(video_tmp_path)
                    video_ext = str(video_entry["ext"])

                    has_cover = False
                    cover_ext = ""
                    cover_tmp_path: Optional[Path] = None
                    if cover_upload_id:
                        cover_entry, cerr = pop_completed_upload(cover_upload_id, "cover")
                        if cerr or cover_entry is None:
                            self.send_json(HTTPStatus.BAD_REQUEST, {"error": cerr or "封面上传无效"})
                            return
                        cover_tmp_path = Path(cover_entry["path"])
                        consumed_paths.append(cover_tmp_path)
                        cover_ext = str(cover_entry["ext"])
                        has_cover = True

                    created_at_input = str(body.get("createdAt") or "").strip()
                    if created_at_input:
                        try:
                            dt.datetime.fromisoformat(created_at_input)
                        except ValueError:
                            self.send_json(
                                HTTPStatus.BAD_REQUEST,
                                {"error": "createdAt 格式错误，请使用 ISO 8601 格式"},
                            )
                            return
                        created_at = created_at_input
                    else:
                        created_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")

                    cfg = load_config()
                    videos_list: List[Dict[str, Any]] = cfg.get("videos", [])
                    existing_ids = {str(v.get("id", "")) for v in videos_list}
                    overwrite = bool(body.get("overwrite", False))
                    replaced_video: Optional[Dict[str, Any]] = None
                    replaced_idx: Optional[int] = None

                    custom_id = str(body.get("id") or "").strip()
                    if custom_id:
                        if not SAFE_ID_RE.match(custom_id):
                            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "视频 ID 仅支持字母、数字、短横线和下划线（最多 64 位）"})
                            return
                        if custom_id in existing_ids:
                            if not overwrite:
                                self.send_json(
                                    HTTPStatus.CONFLICT,
                                    {"error": f"视频 ID '{custom_id}' 已存在，请更换或留空自动生成"},
                                )
                                return
                            for idx, v in enumerate(videos_list):
                                if str(v.get("id", "")) == custom_id:
                                    replaced_video = v
                                    replaced_idx = idx
                                    break
                        video_id = custom_id
                    else:
                        video_id = generate_unique_id(existing_ids, prefix="mv")

                    version = str(body.get("version") or "").strip()
                    subtitle = str(body.get("subtitle") or "").strip()
                    allow_download = bool(body.get("allowDownload", False))
                    download_name = build_download_name(str(body.get("downloadName") or ""), title, version, video_ext)

                    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
                    saved_video_name = f"{video_id}{video_ext}"
                    os.replace(video_tmp_path, VIDEOS_DIR / saved_video_name)
                    consumed_paths.remove(video_tmp_path)

                    saved_cover_name = ""
                    if has_cover and cover_tmp_path is not None:
                        saved_cover_name = f"{video_id}-cover{cover_ext}"
                        os.replace(cover_tmp_path, VIDEOS_DIR / saved_cover_name)
                        consumed_paths.remove(cover_tmp_path)

                    new_video = {
                        "id": video_id,
                        "title": title,
                        "version": version,
                        "subtitle": subtitle,
                        "videoFile": saved_video_name,
                        "coverFile": saved_cover_name,
                        "downloadName": download_name,
                        "allowDownload": allow_download,
                        "createdAt": created_at,
                    }

                    if replaced_idx is not None:
                        videos_list[replaced_idx] = new_video
                    else:
                        videos_list.append(new_video)
                    cfg["videos"] = videos_list
                    save_config(cfg)

                    if replaced_video is not None:
                        cleanup_unreferenced_video_files(replaced_video, videos_list)

                    status_code = HTTPStatus.OK if replaced_video is not None else HTTPStatus.CREATED
                    self.send_json(
                        status_code,
                        {
                            "ok": True,
                            "overwritten": replaced_video is not None,
                            "video": serialize_video(
                                new_video,
                                include_admin_fields=True,
                                base_url=self.get_request_base_url(),
                            ),
                        },
                    )
                    return
                finally:
                    for p in consumed_paths:
                        p.unlink(missing_ok=True)

            parsed_mp = self.read_multipart_stream(MAX_VIDEO_UPLOAD_BYTES, VIDEOS_DIR)
            if parsed_mp is None:
                return
            fields, files = parsed_mp
            try:
                title = fields.get("title", "").strip()
                if not title:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写 MV 标题 (title)"})
                    return

                if "videoFile" not in files or files["videoFile"][2] <= 0:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请上传视频文件 (videoFile)"})
                    return

                orig_video_name, video_tmp_path, _, video_ctype = files["videoFile"]
                video_ext = Path(orig_video_name).suffix.lower() or VIDEO_MIME_TO_EXT.get(video_ctype, ".mp4")
                if video_ext not in ALLOWED_VIDEO_EXTS:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"不支持的视频格式: {video_ext}（支持: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}）"},
                    )
                    return

                has_cover = False
                cover_ext = ""
                cover_tmp_path: Optional[Path] = None
                if "coverFile" in files and files["coverFile"][2] > 0:
                    orig_cover_name, cover_tmp_path, _, cover_ctype = files["coverFile"]
                    cover_ext = Path(orig_cover_name).suffix.lower() or IMAGE_MIME_TO_EXT.get(cover_ctype, "")
                    if cover_ext not in ALLOWED_IMAGE_EXTS:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": f"不支持的封面图片格式: {cover_ext or cover_ctype}（支持: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}）"},
                        )
                        return
                    has_cover = True

                created_at_input = fields.get("createdAt", "").strip()
                if created_at_input:
                    try:
                        dt.datetime.fromisoformat(created_at_input)
                    except ValueError:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": "createdAt 格式错误，请使用 ISO 8601 格式（例如 2026-12-15T20:00:00+08:00）"},
                        )
                        return
                    created_at = created_at_input
                else:
                    created_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")

                cfg = load_config()
                videos_list: List[Dict[str, Any]] = cfg.get("videos", [])
                existing_ids = {str(v.get("id", "")) for v in videos_list}
                overwrite = parse_bool(fields.get("overwrite"), default=False)
                replaced_video: Optional[Dict[str, Any]] = None
                replaced_idx: Optional[int] = None

                custom_id = fields.get("id", "").strip()
                if custom_id:
                    if not SAFE_ID_RE.match(custom_id):
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": "视频 ID 仅支持字母、数字、短横线和下划线（最多 64 位）"})
                        return
                    if custom_id in existing_ids:
                        if not overwrite:
                            self.send_json(
                                HTTPStatus.CONFLICT,
                                {"error": f"视频 ID '{custom_id}' 已存在，请更换、留空自动生成或传入 overwrite=true 覆盖"},
                            )
                            return
                        for idx, v in enumerate(videos_list):
                            if str(v.get("id", "")) == custom_id:
                                replaced_video = v
                                replaced_idx = idx
                                break
                    video_id = custom_id
                else:
                    video_id = generate_unique_id(existing_ids, prefix="mv")

                version = fields.get("version", "").strip()
                subtitle = fields.get("subtitle", "").strip()
                allow_download = parse_bool(fields.get("allowDownload"), default=False)
                download_name = build_download_name(fields.get("downloadName", ""), title, version, video_ext)

                VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
                saved_video_name = f"{video_id}{video_ext}"
                os.replace(video_tmp_path, VIDEOS_DIR / saved_video_name)

                saved_cover_name = ""
                if has_cover and cover_tmp_path is not None:
                    saved_cover_name = f"{video_id}-cover{cover_ext}"
                    os.replace(cover_tmp_path, VIDEOS_DIR / saved_cover_name)

                new_video = {
                    "id": video_id,
                    "title": title,
                    "version": version,
                    "subtitle": subtitle,
                    "videoFile": saved_video_name,
                    "coverFile": saved_cover_name,
                    "downloadName": download_name,
                    "allowDownload": allow_download,
                    "createdAt": created_at,
                }

                if replaced_idx is not None:
                    videos_list[replaced_idx] = new_video
                else:
                    videos_list.append(new_video)
                cfg["videos"] = videos_list
                save_config(cfg)

                if replaced_video is not None:
                    cleanup_unreferenced_video_files(replaced_video, videos_list)

                status_code = HTTPStatus.OK if replaced_video is not None else HTTPStatus.CREATED
                self.send_json(
                    status_code,
                    {
                        "ok": True,
                        "overwritten": replaced_video is not None,
                        "video": serialize_video(
                            new_video,
                            include_admin_fields=True,
                            base_url=self.get_request_base_url(),
                        ),
                    },
                )
                return
            finally:
                cleanup_temp_files(files)

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    # ---------------- PATCH ----------------
    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/admin/songs/"):
            if not self.require_admin():
                return
            song_id = path[len("/api/admin/songs/") :].strip("/")
            if not song_id or "/" in song_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的歌曲 ID"})
                return

            ctype = self.headers.get("Content-Type", "")
            is_multipart = ctype.lower().startswith("multipart/form-data")

            if is_multipart:
                raw = self.read_body(MAX_UPLOAD_BYTES)
                if raw is None:
                    return
                try:
                    fields, files = parse_multipart(ctype, raw)
                except Exception:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "multipart/form-data 请求体解析失败"})
                    return

                cfg = load_config()
                songs_list: List[Dict[str, Any]] = cfg.get("songs", [])
                target = None
                for s in songs_list:
                    if str(s.get("id", "")) == song_id:
                        target = s
                        break
                if not target:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "歌曲不存在"})
                    return

                old_song = dict(target)

                # 1. Validate fields and uploaded files before mutating anything
                if "title" in fields and not fields["title"].strip():
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "歌名 (title) 不能为空"})
                    return

                created_at_input = fields.get("createdAt", "").strip() if "createdAt" in fields else ""
                if created_at_input:
                    try:
                        dt.datetime.fromisoformat(created_at_input)
                    except ValueError:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": "createdAt 格式错误，请使用 ISO 8601 格式（例如 2026-12-08T22:00:00+08:00）"},
                        )
                        return

                replace_audio = False
                new_audio_ext = ""
                audio_bytes = b""
                if "audioFile" in files and files["audioFile"][1]:
                    orig_audio_name, audio_bytes, audio_ctype = files["audioFile"]
                    new_audio_ext = Path(orig_audio_name).suffix.lower() or AUDIO_MIME_TO_EXT.get(audio_ctype, ".mp3")
                    if new_audio_ext not in ALLOWED_AUDIO_EXTS:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": f"不支持的音频格式: {new_audio_ext}（支持: {', '.join(sorted(ALLOWED_AUDIO_EXTS))}）"},
                        )
                        return
                    replace_audio = True

                replace_cover = False
                new_cover_ext = ""
                cover_bytes = b""
                if "coverFile" in files and files["coverFile"][1]:
                    orig_cover_name, cover_bytes, cover_ctype = files["coverFile"]
                    new_cover_ext = Path(orig_cover_name).suffix.lower() or IMAGE_MIME_TO_EXT.get(cover_ctype, "")
                    if new_cover_ext not in ALLOWED_IMAGE_EXTS:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": f"不支持的封面图片格式: {new_cover_ext or cover_ctype}（支持: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}）"},
                        )
                        return
                    replace_cover = True

                lyrics_action = "keep"  # keep | file | text | remove
                new_lrc_ext = ""
                lrc_bytes = b""
                lyrics_text = ""
                if "lyricsFile" in files and files["lyricsFile"][1]:
                    orig_lrc_name, lrc_bytes, _ = files["lyricsFile"]
                    new_lrc_ext = Path(orig_lrc_name).suffix.lower() or ".txt"
                    if new_lrc_ext not in ALLOWED_LYRICS_EXTS:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": f"不支持的歌词文件格式: {new_lrc_ext}（支持: {', '.join(sorted(ALLOWED_LYRICS_EXTS))}）"},
                        )
                        return
                    lyrics_action = "file"
                elif parse_bool(fields.get("removeLyrics"), default=False):
                    lyrics_action = "remove"
                elif "lyricsText" in fields:
                    lyrics_text = fields["lyricsText"].strip()
                    if lyrics_text:
                        has_lrc = bool(re.search(r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]", lyrics_text))
                        new_lrc_ext = ".lrc" if has_lrc else ".txt"
                        lyrics_action = "text"
                    else:
                        lyrics_action = "remove"

                # 2. Apply metadata changes
                if "title" in fields:
                    target["title"] = fields["title"].strip()
                if "version" in fields:
                    target["version"] = fields["version"].strip()
                if "subtitle" in fields:
                    target["subtitle"] = fields["subtitle"].strip()
                if "allowDownload" in fields:
                    target["allowDownload"] = parse_bool(
                        fields.get("allowDownload"),
                        default=bool(target.get("allowDownload", False)),
                    )
                if created_at_input:
                    target["createdAt"] = created_at_input

                # 3. Write replaced files atomically
                SONGS_DIR.mkdir(parents=True, exist_ok=True)
                old_audio_ext = Path(str(old_song.get("audioFile", ""))).suffix.lower() or ".mp3"
                final_audio_ext = new_audio_ext if replace_audio else old_audio_ext

                if replace_audio:
                    saved_audio_name = f"{song_id}{new_audio_ext}"
                    atomic_write_bytes(SONGS_DIR / saved_audio_name, audio_bytes)
                    target["audioFile"] = saved_audio_name

                if "downloadName" in fields:
                    raw_dn = fields["downloadName"].strip()
                    if (
                        replace_audio
                        and new_audio_ext != old_audio_ext
                        and raw_dn
                        and raw_dn == str(old_song.get("downloadName", "")).strip()
                        and raw_dn.lower().endswith(old_audio_ext)
                    ):
                        raw_dn = raw_dn[: -len(old_audio_ext)] + new_audio_ext
                    target["downloadName"] = build_download_name(
                        raw_dn,
                        str(target.get("title", song_id)),
                        str(target.get("version", "")),
                        final_audio_ext,
                    )
                elif replace_audio and new_audio_ext != old_audio_ext:
                    cur_dn = str(target.get("downloadName", "")).strip()
                    if cur_dn and cur_dn.lower().endswith(old_audio_ext):
                        target["downloadName"] = cur_dn[: -len(old_audio_ext)] + new_audio_ext

                if replace_cover:
                    saved_cover_name = f"{song_id}-cover{new_cover_ext}"
                    atomic_write_bytes(SONGS_DIR / saved_cover_name, cover_bytes)
                    target["coverFile"] = saved_cover_name
                elif parse_bool(fields.get("removeCover"), default=False):
                    target["coverFile"] = ""

                if lyrics_action == "file":
                    saved_lyrics_name = f"{song_id}{new_lrc_ext}"
                    atomic_write_bytes(SONGS_DIR / saved_lyrics_name, lrc_bytes)
                    target["lyricsFile"] = saved_lyrics_name
                elif lyrics_action == "text":
                    saved_lyrics_name = f"{song_id}{new_lrc_ext}"
                    atomic_write_bytes(SONGS_DIR / saved_lyrics_name, (lyrics_text + "\n").encode("utf-8"))
                    target["lyricsFile"] = saved_lyrics_name
                elif lyrics_action == "remove":
                    target["lyricsFile"] = ""

                save_config(cfg)
                cleanup_unreferenced_files(old_song, songs_list)

                self.send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "song": serialize_song(target, include_admin_fields=True, base_url=self.get_request_base_url()),
                    },
                )
                return

            # JSON partial update
            raw = self.read_body(1024 * 1024)
            if raw is None:
                return
            try:
                updates = json.loads(raw.decode("utf-8"))
                if not isinstance(updates, dict):
                    raise ValueError("not an object")
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                return

            cfg = load_config()
            songs_list = cfg.get("songs", [])
            target = None
            for s in songs_list:
                if str(s.get("id", "")) == song_id:
                    target = s
                    break
            if not target:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "歌曲不存在"})
                return

            old_song = dict(target)

            if "allowDownload" in updates:
                target["allowDownload"] = bool(updates["allowDownload"])
            for field_name in ("title", "version", "subtitle"):
                if field_name in updates and isinstance(updates[field_name], str):
                    val = updates[field_name].strip()
                    if field_name == "title" and not val:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": "歌名 (title) 不能为空"})
                        return
                    target[field_name] = val
            if "downloadName" in updates and isinstance(updates["downloadName"], str):
                audio_ext = Path(str(target.get("audioFile", ""))).suffix.lower() or ".mp3"
                target["downloadName"] = build_download_name(
                    updates["downloadName"],
                    str(target.get("title", song_id)),
                    str(target.get("version", "")),
                    audio_ext,
                )
            if updates.get("removeCover") is True:
                target["coverFile"] = ""
            if updates.get("removeLyrics") is True:
                target["lyricsFile"] = ""
            elif "lyricsText" in updates and isinstance(updates["lyricsText"], str):
                lrc_text = updates["lyricsText"].strip()
                if lrc_text:
                    has_lrc = bool(re.search(r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]", lrc_text))
                    lrc_ext = ".lrc" if has_lrc else ".txt"
                    saved_lyrics_name = f"{song_id}{lrc_ext}"
                    atomic_write_bytes(SONGS_DIR / saved_lyrics_name, (lrc_text + "\n").encode("utf-8"))
                    target["lyricsFile"] = saved_lyrics_name
                else:
                    target["lyricsFile"] = ""

            save_config(cfg)
            cleanup_unreferenced_files(old_song, songs_list)
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "song": serialize_song(target, include_admin_fields=True, base_url=self.get_request_base_url()),
                },
            )
            return

        # Admin PATCH video MV (multipart/form-data or JSON)
        if path.startswith("/api/admin/videos/"):
            if not self.require_admin():
                return
            video_id = path[len("/api/admin/videos/") :].strip("/")
            if not video_id or "/" in video_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的视频 ID"})
                return

            ctype = self.headers.get("Content-Type", "")
            is_multipart = ctype.lower().startswith("multipart/form-data")

            if is_multipart:
                parsed_mp = self.read_multipart_stream(MAX_VIDEO_UPLOAD_BYTES, VIDEOS_DIR)
                if parsed_mp is None:
                    return
                fields, files = parsed_mp
                try:
                    cfg = load_config()
                    videos_list: List[Dict[str, Any]] = cfg.get("videos", [])
                    target = None
                    for v in videos_list:
                        if str(v.get("id", "")) == video_id:
                            target = v
                            break
                    if not target:
                        self.send_json(HTTPStatus.NOT_FOUND, {"error": "视频不存在"})
                        return

                    old_video = dict(target)

                    if "title" in fields and not fields["title"].strip():
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": "MV 标题 (title) 不能为空"})
                        return

                    created_at_input = fields.get("createdAt", "").strip() if "createdAt" in fields else ""
                    if created_at_input:
                        try:
                            dt.datetime.fromisoformat(created_at_input)
                        except ValueError:
                            self.send_json(
                                HTTPStatus.BAD_REQUEST,
                                {"error": "createdAt 格式错误，请使用 ISO 8601 格式"},
                            )
                            return

                    replace_video = False
                    new_video_ext = ""
                    video_tmp_path: Optional[Path] = None
                    if "videoFile" in files and files["videoFile"][2] > 0:
                        orig_video_name, video_tmp_path, _, video_ctype = files["videoFile"]
                        new_video_ext = Path(orig_video_name).suffix.lower() or VIDEO_MIME_TO_EXT.get(video_ctype, ".mp4")
                        if new_video_ext not in ALLOWED_VIDEO_EXTS:
                            self.send_json(
                                HTTPStatus.BAD_REQUEST,
                                {"error": f"不支持的视频格式: {new_video_ext}（支持: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}）"},
                            )
                            return
                        replace_video = True

                    replace_cover = False
                    new_cover_ext = ""
                    cover_tmp_path: Optional[Path] = None
                    if "coverFile" in files and files["coverFile"][2] > 0:
                        orig_cover_name, cover_tmp_path, _, cover_ctype = files["coverFile"]
                        new_cover_ext = Path(orig_cover_name).suffix.lower() or IMAGE_MIME_TO_EXT.get(cover_ctype, "")
                        if new_cover_ext not in ALLOWED_IMAGE_EXTS:
                            self.send_json(
                                HTTPStatus.BAD_REQUEST,
                                {"error": f"不支持的封面图片格式: {new_cover_ext or cover_ctype}（支持: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}）"},
                            )
                            return
                        replace_cover = True

                    if "title" in fields:
                        target["title"] = fields["title"].strip()
                    if "version" in fields:
                        target["version"] = fields["version"].strip()
                    if "subtitle" in fields:
                        target["subtitle"] = fields["subtitle"].strip()
                    if "allowDownload" in fields:
                        target["allowDownload"] = parse_bool(
                            fields.get("allowDownload"),
                            default=bool(target.get("allowDownload", False)),
                        )
                    if created_at_input:
                        target["createdAt"] = created_at_input

                    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
                    old_video_ext = Path(str(old_video.get("videoFile", ""))).suffix.lower() or ".mp4"
                    final_video_ext = new_video_ext if replace_video else old_video_ext

                    if replace_video and video_tmp_path is not None:
                        saved_video_name = f"{video_id}{new_video_ext}"
                        os.replace(video_tmp_path, VIDEOS_DIR / saved_video_name)
                        target["videoFile"] = saved_video_name

                    if "downloadName" in fields:
                        raw_dn = fields["downloadName"].strip()
                        if (
                            replace_video
                            and new_video_ext != old_video_ext
                            and raw_dn
                            and raw_dn == str(old_video.get("downloadName", "")).strip()
                            and raw_dn.lower().endswith(old_video_ext)
                        ):
                            raw_dn = raw_dn[: -len(old_video_ext)] + new_video_ext
                        target["downloadName"] = build_download_name(
                            raw_dn,
                            str(target.get("title", video_id)),
                            str(target.get("version", "")),
                            final_video_ext,
                        )
                    elif replace_video and new_video_ext != old_video_ext:
                        cur_dn = str(target.get("downloadName", "")).strip()
                        if cur_dn and cur_dn.lower().endswith(old_video_ext):
                            target["downloadName"] = cur_dn[: -len(old_video_ext)] + new_video_ext

                    if replace_cover and cover_tmp_path is not None:
                        saved_cover_name = f"{video_id}-cover{new_cover_ext}"
                        os.replace(cover_tmp_path, VIDEOS_DIR / saved_cover_name)
                        target["coverFile"] = saved_cover_name
                    elif parse_bool(fields.get("removeCover"), default=False):
                        target["coverFile"] = ""

                    save_config(cfg)
                    cleanup_unreferenced_video_files(old_video, videos_list)

                    self.send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "video": serialize_video(
                                target,
                                include_admin_fields=True,
                                base_url=self.get_request_base_url(),
                            ),
                        },
                    )
                    return
                finally:
                    cleanup_temp_files(files)

            # JSON partial update for video (also supports chunked videoUploadId / coverUploadId)
            raw = self.read_body(1024 * 1024)
            if raw is None:
                return
            try:
                updates = json.loads(raw.decode("utf-8"))
                if not isinstance(updates, dict):
                    raise ValueError("not an object")
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                return

            consumed_paths: List[Path] = []
            try:
                cfg = load_config()
                videos_list = cfg.get("videos", [])
                target = None
                for v in videos_list:
                    if str(v.get("id", "")) == video_id:
                        target = v
                        break
                if not target:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "视频不存在"})
                    return

                old_video = dict(target)

                if "title" in updates and isinstance(updates["title"], str) and not updates["title"].strip():
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "MV 标题 (title) 不能为空"})
                    return

                video_upload_id = str(updates.get("videoUploadId") or "").strip()
                cover_upload_id = str(updates.get("coverUploadId") or "").strip()

                replace_video = False
                new_video_ext = ""
                video_tmp_path = None
                if video_upload_id:
                    video_entry, verr = pop_completed_upload(video_upload_id, "video")
                    if verr or video_entry is None:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": verr or "视频上传会话无效"})
                        return
                    video_tmp_path = Path(video_entry["path"])
                    consumed_paths.append(video_tmp_path)
                    new_video_ext = str(video_entry["ext"])
                    replace_video = True

                replace_cover = False
                new_cover_ext = ""
                cover_tmp_path = None
                if cover_upload_id:
                    cover_entry, cerr = pop_completed_upload(cover_upload_id, "cover")
                    if cerr or cover_entry is None:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": cerr or "封面上传会话无效"})
                        return
                    cover_tmp_path = Path(cover_entry["path"])
                    consumed_paths.append(cover_tmp_path)
                    new_cover_ext = str(cover_entry["ext"])
                    replace_cover = True

                if "allowDownload" in updates:
                    target["allowDownload"] = bool(updates["allowDownload"])
                for field_name in ("title", "version", "subtitle"):
                    if field_name in updates and isinstance(updates[field_name], str):
                        target[field_name] = updates[field_name].strip()

                VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
                old_video_ext = Path(str(old_video.get("videoFile", ""))).suffix.lower() or ".mp4"
                final_video_ext = new_video_ext if replace_video else old_video_ext

                if replace_video and video_tmp_path is not None:
                    saved_video_name = f"{video_id}{new_video_ext}"
                    os.replace(video_tmp_path, VIDEOS_DIR / saved_video_name)
                    consumed_paths.remove(video_tmp_path)
                    target["videoFile"] = saved_video_name

                if "downloadName" in updates and isinstance(updates["downloadName"], str):
                    raw_dn = updates["downloadName"].strip()
                    if (
                        replace_video
                        and new_video_ext != old_video_ext
                        and raw_dn
                        and raw_dn == str(old_video.get("downloadName", "")).strip()
                        and raw_dn.lower().endswith(old_video_ext)
                    ):
                        raw_dn = raw_dn[: -len(old_video_ext)] + new_video_ext
                    target["downloadName"] = build_download_name(
                        raw_dn,
                        str(target.get("title", video_id)),
                        str(target.get("version", "")),
                        final_video_ext,
                    )
                elif replace_video and new_video_ext != old_video_ext:
                    cur_dn = str(target.get("downloadName", "")).strip()
                    if cur_dn and cur_dn.lower().endswith(old_video_ext):
                        target["downloadName"] = cur_dn[: -len(old_video_ext)] + new_video_ext

                if replace_cover and cover_tmp_path is not None:
                    saved_cover_name = f"{video_id}-cover{new_cover_ext}"
                    os.replace(cover_tmp_path, VIDEOS_DIR / saved_cover_name)
                    consumed_paths.remove(cover_tmp_path)
                    target["coverFile"] = saved_cover_name
                elif updates.get("removeCover") is True:
                    target["coverFile"] = ""

                save_config(cfg)
                cleanup_unreferenced_video_files(old_video, videos_list)
                self.send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "video": serialize_video(target, include_admin_fields=True, base_url=self.get_request_base_url()),
                    },
                )
                return
            finally:
                for p in consumed_paths:
                    p.unlink(missing_ok=True)

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    # ---------------- DELETE ----------------
    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/admin/songs/"):
            if not self.require_admin():
                return
            song_id = path[len("/api/admin/songs/") :].strip("/")
            cfg = load_config()
            songs = cfg.get("songs", [])
            target = None
            remaining = []
            for s in songs:
                if str(s.get("id", "")) == song_id and target is None:
                    target = s
                else:
                    remaining.append(s)

            if not target:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "歌曲不存在"})
                return

            cfg["songs"] = remaining
            save_config(cfg)

            # Delete unreferenced audio, lyrics & cover files from songs/
            still_used_audio = {str(s.get("audioFile", "")) for s in remaining}
            still_used_lyrics = {str(s.get("lyricsFile", "")) for s in remaining}
            still_used_cover = {str(s.get("coverFile", "")) for s in remaining}

            audio_name = str(target.get("audioFile", ""))
            if audio_name and audio_name not in still_used_audio:
                p = safe_song_file(audio_name)
                if p:
                    p.unlink(missing_ok=True)

            lyrics_name = str(target.get("lyricsFile", ""))
            if lyrics_name and lyrics_name not in still_used_lyrics:
                p = safe_song_file(lyrics_name)
                if p:
                    p.unlink(missing_ok=True)

            cover_name = str(target.get("coverFile", ""))
            if cover_name and cover_name not in still_used_cover:
                p = safe_song_file(cover_name)
                if p:
                    p.unlink(missing_ok=True)

            self.send_json(HTTPStatus.OK, {"ok": True, "deletedId": song_id})
            return

        if path.startswith("/api/admin/uploads/"):
            if not self.require_admin():
                return
            upload_id = path[len("/api/admin/uploads/") :].strip("/")
            if not upload_id or "/" in upload_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的上传 ID"})
                return
            with UPLOAD_LOCK:
                entry = UPLOAD_SESSIONS.pop(upload_id, None)
            if entry:
                Path(entry["path"]).unlink(missing_ok=True)
            self.send_json(HTTPStatus.OK, {"ok": True})
            return

        if path.startswith("/api/admin/videos/"):
            if not self.require_admin():
                return
            video_id = path[len("/api/admin/videos/") :].strip("/")
            if not video_id or "/" in video_id:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的视频 ID"})
                return
            cfg = load_config()
            videos = cfg.get("videos", [])
            target = None
            remaining = []
            for v in videos:
                if str(v.get("id", "")) == video_id and target is None:
                    target = v
                else:
                    remaining.append(v)

            if not target:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "视频不存在"})
                return

            cfg["videos"] = remaining
            save_config(cfg)
            cleanup_unreferenced_video_files(target, remaining)
            self.send_json(HTTPStatus.OK, {"ok": True, "deletedId": video_id})
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


def main() -> None:
    parser = argparse.ArgumentParser(description="Fly H5 music delivery server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    args = parser.parse_args()

    admin_cfg = load_admin_config()
    server = ThreadingHTTPServer((args.host, args.port), MusicDeliveryHandler)
    print(f"Fly Music Delivery Server running at http://127.0.0.1:{args.port}/")
    print(f"Admin panel: http://127.0.0.1:{args.port}{admin_cfg['adminPath']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
