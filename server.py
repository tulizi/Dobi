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
import shutil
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
INTAKES_DIR = BASE_DIR / "intakes"
CONFIG_PATH = SONGS_DIR / "config.json"
ADMIN_CONFIG_PATH = SONGS_DIR / "admin.json"
INTAKES_DATA_PATH = INTAKES_DIR / "intakes.json"

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALLOWED_STATIC_ROOTS = ("css", "js")
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
ALLOWED_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi"}
ALLOWED_LYRICS_EXTS = {".lrc", ".txt"}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_INTAKE_PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
INTAKE_PHOTO_MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
}
MAX_INTAKE_PHOTO_BYTES = 25 * 1024 * 1024  # 25 MB per photo
INTAKE_CATEGORY_META: Dict[str, Tuple[str, int]] = {
    "song_cover": ("song_cover", 1),
    "frame_cover": ("cover", 1),
    "mv_photo": ("mv_photos", 30),
    "character_photo": ("character_photos", 6),
}
INTAKE_PACKAGES: Dict[str, Dict[str, Any]] = {
    "pkg01_digital": {
        "label": "01 定制专属歌曲 · 电子纯享版",
        "price": 99,
        "origPrice": 119,
        "deposit": 50,
        "needsPhotoMv": False,
        "needsAiMv": False,
        "includesFrame": False,
        "allowAddFrame": False,
        "leadTime": "歌曲初稿 1–2 个工作日",
    },
    "pkg01_frame": {
        "label": "01 定制专属歌曲 · 8寸会唱歌音乐相框",
        "price": 179,
        "origPrice": 199,
        "deposit": 90,
        "needsPhotoMv": False,
        "needsAiMv": False,
        "includesFrame": True,
        "allowAddFrame": False,
        "leadTime": "歌曲初稿 1–2 个工作日 · 相框定稿后 2–3 天寄出",
    },
    "pkg02_photo_mv": {
        "label": "02 定制专属照片 MV",
        "price": 199,
        "origPrice": 239,
        "deposit": 100,
        "needsPhotoMv": True,
        "needsAiMv": False,
        "includesFrame": False,
        "allowAddFrame": True,
        "leadTime": "歌曲初稿 1–2 个工作日 · 照片 MV 2–3 个工作日",
    },
    "pkg02_combo": {
        "label": "02 歌 + 照片 MV + 8寸音乐相框组合",
        "price": 269,
        "origPrice": 318,
        "deposit": 130,
        "needsPhotoMv": True,
        "needsAiMv": False,
        "includesFrame": True,
        "allowAddFrame": False,
        "leadTime": "歌曲 1–2 工作日 · 照片 MV 2–3 工作日 · 相框定稿后 2–3 天寄出",
    },
    "pkg03_ai_30s": {
        "label": "03 定制 AI 风格化 MV · 30秒高潮版",
        "price": 359,
        "origPrice": 399,
        "deposit": 180,
        "needsPhotoMv": False,
        "needsAiMv": True,
        "includesFrame": False,
        "allowAddFrame": True,
        "leadTime": "歌曲初稿 1–2 个工作日 · AI MV 定妆后 3–5 个工作日",
    },
    "pkg03_ai_full": {
        "label": "03 定制 AI 风格化 MV · 完整剧情版",
        "price": 899,
        "origPrice": 1199,
        "deposit": 0,
        "needsPhotoMv": False,
        "needsAiMv": True,
        "includesFrame": False,
        "allowAddFrame": True,
        "leadTime": "歌曲初稿 1–2 个工作日 · AI MV 定妆后 3–5 个工作日（完整版按分镜确期）",
    },
}
INTAKE_AI_STYLES = ("羊毛毡风", "黏土风", "皮克斯动画风", "吉卜力风")
INTAKE_ASPECT_RATIOS = ("9:16", "16:9")
INTAKE_STATUSES = ("uploading", "pending", "in_progress", "delivered", "cancelled")
INTAKE_STATUS_LABELS = {
    "uploading": "上传中",
    "pending": "待确认",
    "in_progress": "制作中",
    "delivered": "已交付",
    "cancelled": "已取消",
}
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
INTAKE_LOCK = threading.Lock()
SESSIONS: Dict[str, Tuple[str, float]] = {}  # token -> (username, expires_at)
UPLOAD_SESSIONS: Dict[str, Dict[str, Any]] = {}  # upload_id -> session metadata
INTAKE_UPLOAD_TOKENS: Dict[str, Tuple[str, float]] = {}  # token -> (intake_id, expires_at)
INTAKE_FILE_UPLOADS: Dict[str, Dict[str, Any]] = {}  # upload_id -> chunk session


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


def load_intakes() -> Dict[str, Any]:
    with INTAKE_LOCK:
        if not INTAKES_DATA_PATH.exists():
            return {"intakes": []}
        try:
            with INTAKES_DATA_PATH.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return {"intakes": []}
    if not isinstance(data, dict):
        return {"intakes": []}
    data.setdefault("intakes", [])
    return data


def save_intakes(data: Dict[str, Any]) -> None:
    INTAKES_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = INTAKES_DATA_PATH.with_suffix(".json.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with INTAKE_LOCK:
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, INTAKES_DATA_PATH)


def find_intake(intake_id: str) -> Optional[Dict[str, Any]]:
    data = load_intakes()
    for item in data.get("intakes", []):
        if str(item.get("id", "")) == intake_id:
            return item
    return None


def safe_intake_file(intake_id: str, subdir: str, filename: str) -> Optional[Path]:
    if not intake_id or not SAFE_ID_RE.match(intake_id):
        return None
    if subdir not in ("cover", "song_cover", "mv_photos", "character_photos"):
        return None
    if not filename or "/" in filename or "\\" in filename or filename in (".", ".."):
        return None
    base_sub = (INTAKES_DIR / intake_id / subdir).resolve()
    target = (base_sub / filename).resolve()
    if base_sub not in target.parents or not target.is_file():
        return None
    return target


def create_intake_upload_token(intake_id: str) -> str:
    token = secrets.token_urlsafe(24)
    expires = time.time() + UPLOAD_TTL_SECONDS
    with INTAKE_LOCK:
        now = time.time()
        for k in [tk for tk, (_, exp) in INTAKE_UPLOAD_TOKENS.items() if exp < now]:
            del INTAKE_UPLOAD_TOKENS[k]
        INTAKE_UPLOAD_TOKENS[token] = (intake_id, expires)
    return token


def verify_intake_upload_token(intake_id: str, token: Optional[str]) -> bool:
    if not token:
        return False
    with INTAKE_LOCK:
        entry = INTAKE_UPLOAD_TOKENS.get(token.strip())
        if not entry:
            return False
        owner_id, expires = entry
        if time.time() > expires:
            INTAKE_UPLOAD_TOKENS.pop(token.strip(), None)
            return False
        return hmac.compare_digest(owner_id, intake_id)


def revoke_intake_upload_tokens(intake_id: str) -> None:
    with INTAKE_LOCK:
        for tk in [k for k, (oid, _) in INTAKE_UPLOAD_TOKENS.items() if oid == intake_id]:
            INTAKE_UPLOAD_TOKENS.pop(tk, None)


def prune_stale_intake_uploads() -> None:
    now = time.time()
    stale: List[Dict[str, Any]] = []
    with UPLOAD_LOCK:
        for uid in list(INTAKE_FILE_UPLOADS.keys()):
            if now - INTAKE_FILE_UPLOADS[uid]["updatedAt"] > UPLOAD_TTL_SECONDS:
                stale.append(INTAKE_FILE_UPLOADS.pop(uid))
    for entry in stale:
        Path(entry["path"]).unlink(missing_ok=True)


def build_intake_markdown(intake: Dict[str, Any]) -> str:
    pkg_code = str(intake.get("packageCode", ""))
    pkg_meta = INTAKE_PACKAGES.get(pkg_code, {})
    pkg_label = str(intake.get("packageLabel") or pkg_meta.get("label") or pkg_code)
    add_frame = bool(intake.get("addFrame", False))
    needs_frame = bool(intake.get("needsFrame", False))
    needs_photo_mv = bool(intake.get("needsPhotoMv", False))
    needs_ai_mv = bool(intake.get("needsAiMv", False))
    needs_song_cover = bool(intake.get("needsSongCover", False))

    moods = "、".join(intake.get("moods") or []) or "未指定"
    genres = "、".join(intake.get("genres") or []) or "未指定"
    files = intake.get("files") or {}
    song_cover_files = files.get("song_cover") or []
    cover_files = files.get("frame_cover") or []
    mv_files = files.get("mv_photo") or []
    char_files = files.get("character_photo") or []

    lines: List[str] = [
        f"# 定制采风单：{intake.get('id', '')}",
        "",
        "## 一、订单与档期",
        f"- **状态**：{INTAKE_STATUS_LABELS.get(str(intake.get('status', 'pending')), intake.get('status', ''))}",
        f"- **提交时间**：{intake.get('createdAt', '')}",
        f"- **所选套餐**：{pkg_label}" + ("（+¥79 加配 8寸音乐相框）" if add_frame else ""),
        f"- **下单昵称**：{intake.get('customerNickname', '')}",
        f"- **联系方式/平台账号**：{intake.get('contactInfo', '')}",
        f"- **期望使用日期**：{intake.get('expectedDate') or '未指定'}",
        "",
        "## 二、场景与人物档案",
        f"- **送礼场景**：{intake.get('scene', '')}",
        f"- **歌曲称呼/昵称**：{intake.get('recipientName', '')}",
        f"- **生僻字/多音字拼音**：{intake.get('pronunciationNote') or '无'}",
        f"- **叙述视角**：{intake.get('perspective') or '未指定'}",
        f"- **关键时间/数字锚点**：{intake.get('timeAnchor') or '无'}",
        "",
        "## 三、专属故事采风",
        f"- **难忘的具体瞬间 / 共同回忆**：\n{intake.get('storyMoments', '')}",
        f"- **TA 的特点 / 小习惯 / 专属暗号**：{intake.get('traitsOrQuotes') or '无'}",
        f"- **副歌核心金句（最想对 TA 说的话）**：{intake.get('coreMessage', '')}",
        f"- **忌讳点 / 不能出现的内容**：{intake.get('avoidNote') or '无'}",
        "",
        "## 四、音乐风格偏好",
        f"- **情绪氛围**：{moods}",
        f"- **曲风偏好**：{genres}",
        f"- **节奏快慢**：{intake.get('tempo') or '未指定'}",
        f"- **主唱声线**：{intake.get('vocalType') or '未指定'}",
        f"- **演唱语言**：{intake.get('language') or '纯中文'}",
    ]

    if song_cover_files or needs_song_cover:
        lines.extend([
            "",
            "## 五、歌曲播放页封面照片",
            f"- **封面照片**：`song_cover/{song_cover_files[0].get('filename', '')}`（原名：{song_cover_files[0].get('origName', '')}）"
            if song_cover_files
            else "- **封面照片**：未上传",
        ])

    if needs_photo_mv:
        lines.extend([
            "",
            "## 五、照片 MV 素材",
            f"- **画幅比例**：{intake.get('aspectRatio') or '9:16'}",
            f"- **已上传照片数**：{len(mv_files)} 张",
            f"- **排序 / 高潮照片备注**：{intake.get('mvPhotoNote') or '无'}",
        ])
        for idx, f in enumerate(mv_files, 1):
            lines.append(f"  {idx}. `mv_photos/{f.get('filename', '')}`（原名：{f.get('origName', '')}）")

    if needs_ai_mv:
        lines.extend([
            "",
            "## 五、AI 风格化 MV 素材",
            f"- **画幅比例**：{intake.get('aspectRatio') or '9:16'}",
            f"- **选定画风**：{intake.get('aiStyle') or '未指定'}",
            f"- **已上传人物全身正面照**：{len(char_files)} 张",
            f"- **剧情 / 服装细节补充**：{intake.get('aiExtraNote') or '无'}",
        ])
        for idx, f in enumerate(char_files, 1):
            role_note = f.get("note") or "未标注身份"
            lines.append(f"  {idx}. `character_photos/{f.get('filename', '')}` — 人物身份：{role_note}（原名：{f.get('origName', '')}）")

    if needs_frame:
        lines.extend([
            "",
            "## 六、8寸会唱歌音乐相框寄送",
            f"- **封面照片**：{cover_files[0].get('filename', '') if cover_files else '未上传'}",
            f"- **收货人**：{intake.get('shippingName', '')}",
            f"- **联系电话**：{intake.get('shippingPhone', '')}",
            f"- **收货地址**：{intake.get('shippingAddress', '')}",
        ])

    lines.extend([
        "",
        "## 隐私与内部备注",
        f"- **展示授权**：{'允许去隐私/打码后作为样片展示' if intake.get('allowShowcase') else '严格保密，仅用于本次制作，不公开展示'}",
        f"- **管理员备注**：{intake.get('adminNote') or '无'}",
    ])
    return "\n".join(lines) + "\n"


def serialize_intake(
    intake: Dict[str, Any],
    include_detail: bool = False,
    base_url: str = "",
) -> Dict[str, Any]:
    intake_id = str(intake.get("id", ""))
    encoded_id = quote(intake_id, safe="")
    prefix = base_url.rstrip("/") if base_url else ""
    files = intake.get("files") or {}

    def _enrich_files(cat: str) -> List[Dict[str, Any]]:
        subdir = INTAKE_CATEGORY_META[cat][0]
        out: List[Dict[str, Any]] = []
        for f in files.get(cat) or []:
            fname = str(f.get("filename", ""))
            enc_name = quote(fname, safe="")
            out.append({
                "filename": fname,
                "origName": str(f.get("origName", "")),
                "size": int(f.get("size", 0)),
                "note": str(f.get("note", "")),
                "subdir": subdir,
                "url": f"{prefix}/api/admin/intakes/{encoded_id}/files/{subdir}/{enc_name}",
                "downloadUrl": f"{prefix}/api/admin/intakes/{encoded_id}/files/{subdir}/{enc_name}?download=1",
            })
        return out

    song_cover_list = _enrich_files("song_cover")
    cover_list = _enrich_files("frame_cover")
    mv_list = _enrich_files("mv_photo")
    char_list = _enrich_files("character_photo")

    result: Dict[str, Any] = {
        "id": intake_id,
        "status": str(intake.get("status", "pending")),
        "statusLabel": INTAKE_STATUS_LABELS.get(str(intake.get("status", "pending")), "待确认"),
        "createdAt": str(intake.get("createdAt", "")),
        "updatedAt": str(intake.get("updatedAt", "")),
        "packageCode": str(intake.get("packageCode", "")),
        "packageLabel": str(intake.get("packageLabel", "")),
        "addFrame": bool(intake.get("addFrame", False)),
        "needsFrame": bool(intake.get("needsFrame", False)),
        "needsPhotoMv": bool(intake.get("needsPhotoMv", False)),
        "needsAiMv": bool(intake.get("needsAiMv", False)),
        "needsSongCover": bool(intake.get("needsSongCover", False)),
        "customerNickname": str(intake.get("customerNickname", "")),
        "contactInfo": str(intake.get("contactInfo", "")),
        "expectedDate": str(intake.get("expectedDate", "")),
        "scene": str(intake.get("scene", "")),
        "recipientName": str(intake.get("recipientName", "")),
        "pronunciationNote": str(intake.get("pronunciationNote", "")),
        "perspective": str(intake.get("perspective", "")),
        "timeAnchor": str(intake.get("timeAnchor", "")),
        "storyMoments": str(intake.get("storyMoments", "")),
        "traitsOrQuotes": str(intake.get("traitsOrQuotes", "")),
        "coreMessage": str(intake.get("coreMessage", "")),
        "avoidNote": str(intake.get("avoidNote", "")),
        "moods": list(intake.get("moods") or []),
        "genres": list(intake.get("genres") or []),
        "tempo": str(intake.get("tempo", "")),
        "vocalType": str(intake.get("vocalType", "")),
        "language": str(intake.get("language", "")),
        "aspectRatio": str(intake.get("aspectRatio", "")),
        "mvPhotoNote": str(intake.get("mvPhotoNote", "")),
        "aiStyle": str(intake.get("aiStyle", "")),
        "aiExtraNote": str(intake.get("aiExtraNote", "")),
        "shippingName": str(intake.get("shippingName", "")),
        "shippingPhone": str(intake.get("shippingPhone", "")),
        "shippingAddress": str(intake.get("shippingAddress", "")),
        "allowShowcase": bool(intake.get("allowShowcase", False)),
        "adminNote": str(intake.get("adminNote", "")),
        "fileCounts": {
            "song_cover": len(song_cover_list),
            "frame_cover": len(cover_list),
            "mv_photo": len(mv_list),
            "character_photo": len(char_list),
            "total": len(song_cover_list) + len(cover_list) + len(mv_list) + len(char_list),
        },
        "bundleDownloadUrl": f"{prefix}/api/admin/intakes/{encoded_id}/download",
    }
    if include_detail:
        result["files"] = {
            "song_cover": song_cover_list,
            "frame_cover": cover_list,
            "mv_photo": mv_list,
            "character_photo": char_list,
        }
        result["markdownBrief"] = build_intake_markdown(intake)
    return result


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

        if norm_path in ("/intake", "/intake.html"):
            self.serve_file(BASE_DIR / "intake.html")
            return

        if norm_path in ("/mv", "/mv.html"):
            self.serve_file(BASE_DIR / "mv.html")
            return

        clean = rel_path.lstrip("/")
        first_seg = clean.split("/", 1)[0]
        if first_seg in ("songs", "videos", "intakes"):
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

        # Admin: GET /api/admin/intakes
        if path == "/api/admin/intakes":
            if not self.require_admin():
                return
            data = load_intakes()
            base_url = self.get_request_base_url()
            items = sorted(data.get("intakes", []), key=lambda x: str(x.get("createdAt", "")), reverse=True)
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "intakes": [serialize_intake(it, include_detail=False, base_url=base_url) for it in items],
                },
            )
            return

        # Admin: GET /api/admin/intakes/<intakeId>/download (ZIP bundle with brief.md + metadata.json + photos)
        if path.startswith("/api/admin/intakes/") and path.endswith("/download"):
            if not self.require_admin():
                return
            intake_id = path[len("/api/admin/intakes/") : -len("/download")].strip("/")
            if not intake_id or "/" in intake_id or not SAFE_ID_RE.match(intake_id):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的采风单 ID"})
                return
            intake = find_intake(intake_id)
            if not intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return
            buf = io.BytesIO()
            brief_md = build_intake_markdown(intake)
            meta_json = json.dumps(serialize_intake(intake, include_detail=True), ensure_ascii=False, indent=2) + "\n"
            files_map = intake.get("files") or {}
            with zipfile.ZipFile(buf, mode="w") as zf:
                zf.writestr("brief.md", brief_md.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
                zf.writestr("metadata.json", meta_json.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
                for cat, (subdir, _) in INTAKE_CATEGORY_META.items():
                    for f in files_map.get(cat) or []:
                        fname = str(f.get("filename", ""))
                        fpath = safe_intake_file(intake_id, subdir, fname)
                        if fpath:
                            zf.write(fpath, arcname=f"{subdir}/{fname}", compress_type=zipfile.ZIP_STORED)
            nickname = re.sub(r'[\\/\r\n"\s]+', "_", str(intake.get("customerNickname", ""))).strip("_")
            dl_name = f"{intake_id}_{nickname}.zip" if nickname else f"{intake_id}.zip"
            self.send_attachment(
                buf.getvalue(),
                filename=dl_name,
                fallback_filename=f"{intake_id}.zip",
                content_type="application/zip",
            )
            return

        # Admin: GET /api/admin/intakes/<intakeId>/files/<subdir>/<filename>
        if path.startswith("/api/admin/intakes/") and "/files/" in path:
            if not self.require_admin():
                return
            rest = path[len("/api/admin/intakes/") :]
            parts = rest.split("/")
            if len(parts) != 4 or parts[1] != "files":
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的素材路径"})
                return
            intake_id, _, subdir, fname = parts
            fpath = safe_intake_file(intake_id, subdir, fname)
            if not fpath:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "素材文件不存在"})
                return
            as_dl = parse_bool(query.get("download", ["false"])[0], default=False)
            mime_type = mimetypes.guess_type(str(fpath))[0] or "application/octet-stream"
            if as_dl:
                self.send_attachment(fpath.read_bytes(), filename=fname, fallback_filename=fname, content_type=mime_type)
            else:
                data_bytes = fpath.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime_type)
                self.send_header("Content-Length", str(len(data_bytes)))
                self.send_header("Cache-Control", "private, max-age=300")
                self.end_headers()
                self.wfile.write(data_bytes)
            return

        # Admin: GET /api/admin/intakes/<intakeId>
        if path.startswith("/api/admin/intakes/"):
            if not self.require_admin():
                return
            intake_id = path[len("/api/admin/intakes/") :].strip("/")
            if not intake_id or "/" in intake_id or not SAFE_ID_RE.match(intake_id):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的采风单 ID"})
                return
            intake = find_intake(intake_id)
            if not intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "intake": serialize_intake(intake, include_detail=True, base_url=self.get_request_base_url()),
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

        # Public: POST /api/intakes (create customer intake brief)
        if path == "/api/intakes":
            raw = self.read_body(256 * 1024)
            if raw is None:
                return
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("not dict")
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求 JSON 格式无效"})
                return

            pkg_code = str(body.get("packageCode") or "").strip()
            if pkg_code not in INTAKE_PACKAGES:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请选择有效的定制套餐"})
                return
            pkg_meta = INTAKE_PACKAGES[pkg_code]

            add_frame = bool(body.get("addFrame", False)) and bool(pkg_meta.get("allowAddFrame", False))
            needs_frame = bool(pkg_meta.get("includesFrame", False)) or add_frame
            needs_photo_mv = bool(pkg_meta.get("needsPhotoMv", False))
            needs_ai_mv = bool(pkg_meta.get("needsAiMv", False))

            customer_nickname = str(body.get("customerNickname") or "").strip()[:80]
            contact_info = str(body.get("contactInfo") or "").strip()[:120]
            expected_date = str(body.get("expectedDate") or "").strip()[:30]
            scene = str(body.get("scene") or "").strip()[:60]
            recipient_name = str(body.get("recipientName") or "").strip()[:80]
            pronunciation_note = str(body.get("pronunciationNote") or "").strip()[:120]
            perspective = str(body.get("perspective") or "").strip()[:40]
            time_anchor = str(body.get("timeAnchor") or "").strip()[:120]
            story_moments = str(body.get("storyMoments") or "").strip()[:3000]
            traits_or_quotes = str(body.get("traitsOrQuotes") or "").strip()[:1000]
            core_message = str(body.get("coreMessage") or "").strip()[:300]
            avoid_note = str(body.get("avoidNote") or "").strip()[:500]
            moods = [str(x).strip()[:30] for x in (body.get("moods") or []) if str(x).strip()][:4]
            genres = [str(x).strip()[:30] for x in (body.get("genres") or []) if str(x).strip()][:4]
            tempo = str(body.get("tempo") or "").strip()[:40]
            vocal_type = str(body.get("vocalType") or "").strip()[:40]
            language = str(body.get("language") or "纯中文").strip()[:40]

            aspect_ratio = str(body.get("aspectRatio") or "").strip()
            mv_photo_note = str(body.get("mvPhotoNote") or "").strip()[:600]
            ai_style = str(body.get("aiStyle") or "").strip()
            ai_extra_note = str(body.get("aiExtraNote") or "").strip()[:1000]

            shipping_name = str(body.get("shippingName") or "").strip()[:60]
            shipping_phone = str(body.get("shippingPhone") or "").strip()[:40]
            shipping_address = str(body.get("shippingAddress") or "").strip()[:300]

            allow_showcase = bool(body.get("allowShowcase", False))
            agreed_notice = bool(body.get("agreedNotice", False))
            expect_files = bool(body.get("expectFiles", False))

            if not customer_nickname:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写您的下单昵称"})
                return
            if not contact_info:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写联系方式或下单平台账号"})
                return
            if not scene:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请选择送礼场景"})
                return
            if not recipient_name:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写想写进歌里的称呼/昵称"})
                return
            if not story_moments:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写 2–3 件难忘的具体小事或回忆"})
                return
            if not core_message:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请填写最想借这首歌对 TA 说的一句话"})
                return
            if not agreed_notice:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请先勾选确认下单须知"})
                return

            if needs_photo_mv or needs_ai_mv:
                if aspect_ratio not in INTAKE_ASPECT_RATIOS:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请选择 MV 画幅比例（9:16 或 16:9）"})
                    return
            else:
                aspect_ratio = ""

            if needs_ai_mv:
                if ai_style not in INTAKE_AI_STYLES:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"请选择 AI MV 画风（{' / '.join(INTAKE_AI_STYLES)}）"},
                    )
                    return
            else:
                ai_style = ""
                ai_extra_note = ""

            if not needs_photo_mv:
                mv_photo_note = ""

            if needs_frame:
                if not shipping_name or not shipping_phone or not shipping_address:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请完整填写 8寸音乐相框的收货人、手机号与收货地址"})
                    return
            else:
                shipping_name = ""
                shipping_phone = ""
                shipping_address = ""

            data = load_intakes()
            existing_ids = {str(x.get("id", "")) for x in data.get("intakes", [])}
            intake_id = generate_unique_id(existing_ids, prefix="IN")
            now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            needs_song_cover = not (needs_frame or needs_photo_mv or needs_ai_mv)
            needs_any_file = needs_frame or needs_photo_mv or needs_ai_mv or needs_song_cover
            init_status = "uploading" if (needs_any_file or expect_files) else "pending"

            record: Dict[str, Any] = {
                "id": intake_id,
                "status": init_status,
                "createdAt": now_iso,
                "updatedAt": now_iso,
                "packageCode": pkg_code,
                "packageLabel": pkg_meta["label"],
                "addFrame": add_frame,
                "needsFrame": needs_frame,
                "needsPhotoMv": needs_photo_mv,
                "needsAiMv": needs_ai_mv,
                "needsSongCover": needs_song_cover,
                "customerNickname": customer_nickname,
                "contactInfo": contact_info,
                "expectedDate": expected_date,
                "scene": scene,
                "recipientName": recipient_name,
                "pronunciationNote": pronunciation_note,
                "perspective": perspective,
                "timeAnchor": time_anchor,
                "storyMoments": story_moments,
                "traitsOrQuotes": traits_or_quotes,
                "coreMessage": core_message,
                "avoidNote": avoid_note,
                "moods": moods,
                "genres": genres,
                "tempo": tempo,
                "vocalType": vocal_type,
                "language": language,
                "aspectRatio": aspect_ratio,
                "mvPhotoNote": mv_photo_note,
                "aiStyle": ai_style,
                "aiExtraNote": ai_extra_note,
                "shippingName": shipping_name,
                "shippingPhone": shipping_phone,
                "shippingAddress": shipping_address,
                "allowShowcase": allow_showcase,
                "adminNote": "",
                "files": {
                    "song_cover": [],
                    "frame_cover": [],
                    "mv_photo": [],
                    "character_photo": [],
                },
            }

            data["intakes"].append(record)
            save_intakes(data)

            upload_token = create_intake_upload_token(intake_id) if init_status == "uploading" else ""
            self.send_json(
                HTTPStatus.CREATED,
                {
                    "ok": True,
                    "id": intake_id,
                    "status": init_status,
                    "uploadToken": upload_token,
                    "chunkSize": DEFAULT_UPLOAD_CHUNK_BYTES,
                    "packageLabel": pkg_meta["label"],
                    "leadTime": pkg_meta["leadTime"],
                },
            )
            return

        # Public intake chunked photo upload: init
        if path.startswith("/api/intakes/") and path.endswith("/files/init"):
            intake_id = path[len("/api/intakes/") : -len("/files/init")].strip("/")
            token = self.headers.get("X-Intake-Token")
            if not intake_id or "/" in intake_id or not verify_intake_upload_token(intake_id, token):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "上传凭证无效或已过期，请重新提交"})
                return
            prune_stale_intake_uploads()
            raw = self.read_body(32 * 1024)
            if raw is None:
                return
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求格式错误"})
                return

            category = str(body.get("category") or "").strip()
            if category not in INTAKE_CATEGORY_META:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的素材分类"})
                return
            subdir, max_count = INTAKE_CATEGORY_META[category]

            intake = find_intake(intake_id)
            if not intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return
            if category == "frame_cover" and not intake.get("needsFrame"):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "当前套餐不需要上传相框封面"})
                return
            if category == "mv_photo" and not intake.get("needsPhotoMv"):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "当前套餐不需要上传照片 MV 素材"})
                return
            if category == "character_photo" and not intake.get("needsAiMv"):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "当前套餐不需要上传人物全身正面照"})
                return

            existing_files = (intake.get("files") or {}).get(category) or []
            if len(existing_files) >= max_count:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": f"该类照片最多上传 {max_count} 张"})
                return

            filename = str(body.get("filename") or "").strip()
            mime_type = str(body.get("mimeType") or "").strip().lower()
            note = str(body.get("note") or "").strip()[:80]
            try:
                expected_size = int(body.get("size", 0))
            except (TypeError, ValueError):
                expected_size = 0
            if expected_size <= 0 or expected_size > MAX_INTAKE_PHOTO_BYTES:
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"单张图片大小无效或超过上限（上限 {MAX_INTAKE_PHOTO_BYTES // (1024 * 1024)} MB）"},
                )
                return

            ext = Path(filename).suffix.lower() or INTAKE_PHOTO_MIME_TO_EXT.get(mime_type, "")
            if ext not in ALLOWED_INTAKE_PHOTO_EXTS:
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"不支持的图片格式: {ext or mime_type}（支持 JPG / PNG / WebP / HEIC）"},
                )
                return

            target_dir = INTAKES_DIR / intake_id / subdir
            target_dir.mkdir(parents=True, exist_ok=True)
            upload_id = secrets.token_hex(16)
            fd, tmp_name = tempfile.mkstemp(prefix=".intake-", suffix=".tmp", dir=str(target_dir))
            os.close(fd)
            now = time.time()
            with UPLOAD_LOCK:
                INTAKE_FILE_UPLOADS[upload_id] = {
                    "id": upload_id,
                    "intakeId": intake_id,
                    "category": category,
                    "subdir": subdir,
                    "origName": filename or f"photo{ext}",
                    "ext": ext,
                    "note": note,
                    "expectedSize": expected_size,
                    "receivedSize": 0,
                    "path": tmp_name,
                    "createdAt": now,
                    "updatedAt": now,
                }
            self.send_json(
                HTTPStatus.CREATED,
                {"ok": True, "uploadId": upload_id, "chunkSize": DEFAULT_UPLOAD_CHUNK_BYTES},
            )
            return

        # Public intake chunked photo upload: append chunk
        if path.startswith("/api/intakes/") and "/files/" in path and path.endswith("/chunk"):
            rest = path[len("/api/intakes/") : -len("/chunk")]
            parts = rest.split("/")
            if len(parts) != 3 or parts[1] != "files":
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的上传路径"})
                return
            intake_id, _, upload_id = parts
            if not verify_intake_upload_token(intake_id, self.headers.get("X-Intake-Token")):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "上传凭证无效或已过期"})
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
                entry = INTAKE_FILE_UPLOADS.get(upload_id)
                if not entry or entry["intakeId"] != intake_id:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "图片上传会话不存在或已过期"})
                    return
                if offset != entry["receivedSize"]:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {"error": f"分片偏移不一致（期望 {entry['receivedSize']}，收到 {offset}）"},
                    )
                    return
                if entry["receivedSize"] + len(chunk_data) > entry["expectedSize"]:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "分片数据超出声明大小"})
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

            self.send_json(HTTPStatus.OK, {"ok": True, "receivedSize": received, "expectedSize": expected})
            return

        # Public intake chunked photo upload: complete single file
        if path.startswith("/api/intakes/") and "/files/" in path and path.endswith("/complete"):
            rest = path[len("/api/intakes/") : -len("/complete")]
            parts = rest.split("/")
            if len(parts) != 3 or parts[1] != "files":
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的上传路径"})
                return
            intake_id, _, upload_id = parts
            if not verify_intake_upload_token(intake_id, self.headers.get("X-Intake-Token")):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "上传凭证无效或已过期"})
                return

            with UPLOAD_LOCK:
                entry = INTAKE_FILE_UPLOADS.pop(upload_id, None)
            if not entry or entry["intakeId"] != intake_id:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "图片上传会话不存在或已过期"})
                return
            tmp_path = Path(entry["path"])
            if entry["receivedSize"] != entry["expectedSize"] or not tmp_path.is_file():
                tmp_path.unlink(missing_ok=True)
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "图片尚未上传完整，请重试"})
                return

            data = load_intakes()
            target_intake = None
            for item in data.get("intakes", []):
                if str(item.get("id", "")) == intake_id:
                    target_intake = item
                    break
            if not target_intake:
                tmp_path.unlink(missing_ok=True)
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return

            cat = entry["category"]
            subdir, max_count = INTAKE_CATEGORY_META[cat]
            files_list = target_intake.setdefault("files", {}).setdefault(cat, [])
            if len(files_list) >= max_count:
                tmp_path.unlink(missing_ok=True)
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": f"该类照片最多上传 {max_count} 张"})
                return

            seq = len(files_list) + 1
            safe_stem = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff_-]+", "_", Path(entry["origName"]).stem).strip("_")[:32]
            if not safe_stem:
                safe_stem = "photo"
            final_name = f"{seq:02d}_{safe_stem}_{secrets.token_hex(2)}{entry['ext']}"
            final_path = INTAKES_DIR / intake_id / subdir / final_name
            final_path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(tmp_path, final_path)

            file_meta = {
                "filename": final_name,
                "origName": entry["origName"],
                "size": entry["expectedSize"],
                "note": entry["note"],
            }
            files_list.append(file_meta)
            target_intake["updatedAt"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            save_intakes(data)

            self.send_json(HTTPStatus.OK, {"ok": True, "file": file_meta})
            return

        # Public intake finalize after photo uploads
        if path.startswith("/api/intakes/") and path.endswith("/complete"):
            intake_id = path[len("/api/intakes/") : -len("/complete")].strip("/")
            if not intake_id or "/" in intake_id or not verify_intake_upload_token(intake_id, self.headers.get("X-Intake-Token")):
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "上传凭证无效或已过期"})
                return
            data = load_intakes()
            target_intake = None
            for item in data.get("intakes", []):
                if str(item.get("id", "")) == intake_id:
                    target_intake = item
                    break
            if not target_intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return

            files_map = target_intake.get("files") or {}
            if target_intake.get("needsSongCover") and len(files_map.get("song_cover") or []) < 1:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请上传 1 张歌曲播放页封面照片"})
                return
            if target_intake.get("needsFrame") and len(files_map.get("frame_cover") or []) < 1:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请上传 1 张 8寸音乐相框封面照片"})
                return
            if target_intake.get("needsPhotoMv") and len(files_map.get("mv_photo") or []) < 1:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请至少上传 1 张照片 MV 素材"})
                return
            if target_intake.get("needsAiMv") and len(files_map.get("character_photo") or []) < 1:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请至少上传 1 张相关人物的全身正面照"})
                return

            target_intake["status"] = "pending"
            target_intake["updatedAt"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            save_intakes(data)
            revoke_intake_upload_tokens(intake_id)
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "id": intake_id,
                    "status": "pending",
                    "fileCounts": {
                        "song_cover": len(files_map.get("song_cover") or []),
                        "frame_cover": len(files_map.get("frame_cover") or []),
                        "mv_photo": len(files_map.get("mv_photo") or []),
                        "character_photo": len(files_map.get("character_photo") or []),
                    },
                },
            )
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

        if path.startswith("/api/admin/intakes/"):
            if not self.require_admin():
                return
            intake_id = path[len("/api/admin/intakes/") :].strip("/")
            if not intake_id or "/" in intake_id or not SAFE_ID_RE.match(intake_id):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的采风单 ID"})
                return
            raw = self.read_body(64 * 1024)
            if raw is None:
                return
            try:
                updates = json.loads(raw.decode("utf-8"))
                if not isinstance(updates, dict):
                    raise ValueError("not dict")
            except Exception:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "请求 JSON 格式无效"})
                return

            data = load_intakes()
            target_intake = None
            for item in data.get("intakes", []):
                if str(item.get("id", "")) == intake_id:
                    target_intake = item
                    break
            if not target_intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return

            if "status" in updates:
                new_status = str(updates["status"]).strip()
                if new_status not in INTAKE_STATUSES:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的状态值"})
                    return
                target_intake["status"] = new_status
            if "adminNote" in updates:
                target_intake["adminNote"] = str(updates["adminNote"] or "").strip()[:1000]
            target_intake["updatedAt"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            save_intakes(data)

            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "intake": serialize_intake(target_intake, include_detail=True, base_url=self.get_request_base_url()),
                },
            )
            return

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

        if path.startswith("/api/admin/intakes/"):
            if not self.require_admin():
                return
            intake_id = path[len("/api/admin/intakes/") :].strip("/")
            if not intake_id or "/" in intake_id or not SAFE_ID_RE.match(intake_id):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "无效的采风单 ID"})
                return
            data = load_intakes()
            items = data.get("intakes", [])
            target_intake = None
            remaining_items = []
            for it in items:
                if str(it.get("id", "")) == intake_id and target_intake is None:
                    target_intake = it
                else:
                    remaining_items.append(it)
            if not target_intake:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "采风单不存在"})
                return
            data["intakes"] = remaining_items
            save_intakes(data)
            revoke_intake_upload_tokens(intake_id)
            folder = (INTAKES_DIR / intake_id).resolve()
            if INTAKES_DIR.resolve() in folder.parents and folder.is_dir():
                shutil.rmtree(folder, ignore_errors=True)
            self.send_json(HTTPStatus.OK, {"ok": True, "deletedId": intake_id})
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
