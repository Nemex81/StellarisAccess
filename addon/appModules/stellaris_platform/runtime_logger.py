"""Asynchronous dual-level runtime logger (LIGHT / DEBUG) for StellarisAccess."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
import json
import os
from pathlib import Path
import queue
import tempfile
import threading
import time
import traceback
from typing import Any, IO

_LIGHT_MAX_BYTES = 2 * 1024 * 1024
_LIGHT_BACKUP_COUNT = 2
_DEBUG_MAX_BYTES = 10 * 1024 * 1024
_DEBUG_BACKUP_COUNT = 3
_LOG_FILENAME = "stellaris_access_runtime.log"
_CONFIG_FILENAME = "logger_config.json"


class RuntimeLogLevel(str, Enum):
    """Supported runtime logging levels."""

    LIGHT = "light"
    DEBUG = "debug"


def _coerce_level(value: Any, default: RuntimeLogLevel = RuntimeLogLevel.LIGHT) -> RuntimeLogLevel:
    if isinstance(value, RuntimeLogLevel):
        return value
    raw = str(value or "").strip().lower()
    if raw == RuntimeLogLevel.DEBUG.value:
        return RuntimeLogLevel.DEBUG
    if raw == RuntimeLogLevel.LIGHT.value:
        return RuntimeLogLevel.LIGHT
    return default


def resolve_runtime_log_dir(override_dir: str | Path | None = None) -> Path:
    """Resolve local runtime log directory outside OneDrive and the add-on folder."""
    if override_dir is not None and str(override_dir).strip():
        return Path(override_dir)
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return Path(local_app) / "StellarisAccess" / "logs"
    temp_root = os.environ.get("TEMP", "").strip() or tempfile.gettempdir()
    return Path(temp_root) / "StellarisAccess" / "logs"


def resolve_diagnostics_dir(override_dir: str | Path | None = None) -> Path:
    """Resolve local diagnostics snapshot directory outside OneDrive and the add-on folder."""
    if override_dir is not None and str(override_dir).strip():
        return Path(override_dir)
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return Path(local_app) / "StellarisAccess" / "diagnostics"
    temp_root = os.environ.get("TEMP", "").strip() or tempfile.gettempdir()
    return Path(temp_root) / "StellarisAccess" / "diagnostics"


def _fallback_temp_log_dir() -> Path:
    temp_root = os.environ.get("TEMP", "").strip() or tempfile.gettempdir()
    return Path(temp_root) / "StellarisAccess" / "logs"


def _rotation_params(level: RuntimeLogLevel) -> tuple[int, int]:
    if level == RuntimeLogLevel.DEBUG:
        return _DEBUG_MAX_BYTES, _DEBUG_BACKUP_COUNT
    return _LIGHT_MAX_BYTES, _LIGHT_BACKUP_COUNT


class RuntimeFileLogger:
    """Thread-safe asynchronous rotating file logger with zero dependency on logging.handlers."""

    def __init__(
        self,
        log_dir: str | Path | None = None,
        *,
        default_level: RuntimeLogLevel | str = RuntimeLogLevel.LIGHT,
        enabled: bool = True,
        use_config_file: bool = True,
    ) -> None:
        self._lock = threading.RLock()
        self._flush_cond = threading.Condition()
        self._closed = False
        self._use_config_file = bool(use_config_file)
        self._level = _coerce_level(default_level, RuntimeLogLevel.LIGHT)
        self._max_bytes, self._backup_count = _rotation_params(self._level)
        self._log_dir: Path | None = None
        self._log_file_path: Path | None = None
        self._config_file_path: Path | None = None
        self._queue: queue.SimpleQueue[str | None] | None = None
        self._worker: threading.Thread | None = None
        self._fp: IO[str] | None = None
        self._enqueued_count: int = 0
        self._handled_count: int = 0

        if not enabled:
            return

        candidates = [resolve_runtime_log_dir(log_dir)]
        if log_dir is None:
            fb = _fallback_temp_log_dir()
            if fb != candidates[0]:
                candidates.append(fb)

        for cand in candidates:
            if self._try_initialize_dir(cand, default_level=self._level):
                return

        self._log_dir = None
        self._log_file_path = None
        self._config_file_path = None

    def _try_initialize_dir(self, target_dir: Path, *, default_level: RuntimeLogLevel) -> bool:
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            cfg_path = target_dir / _CONFIG_FILENAME
            log_path = target_dir / _LOG_FILENAME
            level = (
                self._read_persisted_level(cfg_path, default_level=default_level)
                if self._use_config_file
                else _coerce_level(default_level, RuntimeLogLevel.LIGHT)
            )
            max_bytes, backup_count = _rotation_params(level)

            fp = open(log_path, "a", encoding="utf-8", newline="\r\n")
            self._fp = fp
            log_queue: queue.SimpleQueue[str | None] = queue.SimpleQueue()

            self._log_dir = target_dir
            self._config_file_path = cfg_path
            self._log_file_path = log_path
            self._level = level
            self._max_bytes = max_bytes
            self._backup_count = backup_count
            self._queue = log_queue

            worker = threading.Thread(
                target=self._worker_loop,
                args=(log_queue,),
                name="StellarisAccessRuntimeLogger",
                daemon=True,
            )
            self._worker = worker
            worker.start()
            return True
        except Exception:
            self._cleanup_partial_init()
            return False

    def _cleanup_partial_init(self) -> None:
        if self._queue is not None and self._worker is not None and self._worker.is_alive():
            try:
                self._queue.put(None)
                self._worker.join(timeout=1.5)
            except Exception:
                pass
        if self._fp is not None:
            try:
                self._fp.close()
            except Exception:
                pass
            self._fp = None
        self._worker = None
        self._queue = None
        self._log_dir = None
        self._config_file_path = None
        self._log_file_path = None

    def _worker_loop(self, q: queue.SimpleQueue[str | None]) -> None:
        while True:
            item = q.get()
            if item is None:
                break
            try:
                self._write_and_rotate(item)
            except Exception:
                pass
            finally:
                with self._flush_cond:
                    self._handled_count += 1
                    self._flush_cond.notify_all()

    def _write_and_rotate(self, line: str) -> None:
        log_path = self._log_file_path
        if log_path is None:
            return
        with self._lock:
            max_bytes = self._max_bytes
            backup_count = self._backup_count
            if self._fp is None:
                self._fp = open(log_path, "a", encoding="utf-8", newline="\r\n")
            fp = self._fp
            fp.write(line)
            fp.flush()
            try:
                cur_size = fp.tell()
            except OSError:
                cur_size = 0
            if max_bytes > 0 and cur_size >= max_bytes:
                try:
                    fp.close()
                except Exception:
                    pass
                self._fp = None
                self._rotate_files(log_path, backup_count)
                self._fp = open(log_path, "a", encoding="utf-8", newline="\r\n")

    @staticmethod
    def _rotate_files(log_path: Path, backup_count: int) -> None:
        if backup_count <= 0:
            try:
                log_path.unlink(missing_ok=True)
            except OSError:
                pass
            return
        for idx in range(backup_count - 1, 0, -1):
            src = Path(f"{log_path}.{idx}")
            dst = Path(f"{log_path}.{idx + 1}")
            if src.exists():
                try:
                    os.replace(str(src), str(dst))
                except OSError:
                    pass
        first_bak = Path(f"{log_path}.1")
        if log_path.exists():
            try:
                os.replace(str(log_path), str(first_bak))
            except OSError:
                pass

    @staticmethod
    def _read_persisted_level(cfg_path: Path, *, default_level: RuntimeLogLevel) -> RuntimeLogLevel:
        try:
            if not cfg_path.exists():
                return default_level
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return _coerce_level(data.get("level"), default_level)
        except Exception:
            pass
        return default_level

    @staticmethod
    def _write_persisted_level(cfg_path: Path | None, level: RuntimeLogLevel) -> None:
        if cfg_path is None:
            return
        tmp_path: Path | None = None
        try:
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            payload = (json.dumps({"level": level.value}, ensure_ascii=False, indent=2) + "\n").replace("\n", "\r\n")
            tmp_path = cfg_path.with_suffix(".tmp")
            tmp_path.write_bytes(payload.encode("utf-8"))
            os.replace(str(tmp_path), str(cfg_path))
        except OSError:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    @property
    def level(self) -> RuntimeLogLevel:
        with self._lock:
            return self._level

    @property
    def level_name(self) -> str:
        with self._lock:
            return self._level.value

    @property
    def max_bytes(self) -> int:
        with self._lock:
            return self._max_bytes

    @property
    def backup_count(self) -> int:
        with self._lock:
            return self._backup_count

    @property
    def log_file_path(self) -> Path | None:
        return self._log_file_path

    @property
    def config_file_path(self) -> Path | None:
        return self._config_file_path

    def is_debug(self) -> bool:
        with self._lock:
            return self._level == RuntimeLogLevel.DEBUG and not self._closed and self._queue is not None

    def set_level(self, level: RuntimeLogLevel | str) -> RuntimeLogLevel:
        """Hot-switch runtime log level, update rotation limits under lock, and persist config."""
        new_level = _coerce_level(level, RuntimeLogLevel.LIGHT)
        with self._lock:
            if self._closed or self._queue is None:
                return self._level
            self._level = new_level
            self._max_bytes, self._backup_count = _rotation_params(new_level)
            if self._use_config_file:
                self._write_persisted_level(self._config_file_path, new_level)
        self.log_info("logger", f"Livello log runtime impostato su {new_level.value.upper()}")
        return new_level

    def toggle_level(self) -> RuntimeLogLevel:
        """Toggle between LIGHT and DEBUG runtime logging levels under lock."""
        with self._lock:
            target = RuntimeLogLevel.LIGHT if self.is_debug() else RuntimeLogLevel.DEBUG
            return self.set_level(target)

    @staticmethod
    def _format_record(level_name: str, category: str, message: str, *, exc_text: str = "") -> str:
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S.") + f"{now.microsecond // 1000:03d}"
        cat = " ".join((category or "general").split()).strip() or "general"
        clean = " ".join((message or "").split()).strip()
        body = f"[{cat}] {clean}" if clean else f"[{cat}]"
        line = f"{ts} [{level_name}] {body}\n"
        if exc_text:
            line += exc_text.rstrip() + "\n"
        return line

    def _enqueue(
        self,
        level_name: str,
        category: str,
        message: str,
        *,
        exc_text: str = "",
        debug_only: bool = False,
    ) -> None:
        with self._lock:
            if self._closed or self._queue is None:
                return
            if debug_only and self._level != RuntimeLogLevel.DEBUG:
                return
            q = self._queue
            line = self._format_record(level_name, category, message, exc_text=exc_text)
            self._enqueued_count += 1
            q.put(line)

    def log_info(self, category: str, message: str) -> None:
        self._enqueue("INFO", category, message)

    def log_warning(self, category: str, message: str) -> None:
        self._enqueue("WARNING", category, message)

    def log_error(self, category: str, message: str, *, exc_info: bool = False) -> None:
        exc_text = traceback.format_exc() if exc_info else ""
        if exc_text.strip() == "NoneType: None":
            exc_text = ""
        self._enqueue("ERROR", category, message, exc_text=exc_text)

    def log_debug(self, category: str, message: str) -> None:
        self._enqueue("DEBUG", category, message, debug_only=True)

    def flush(self) -> None:
        """Wait deterministically until all enqueued records are written and flushed."""
        with self._lock:
            if self._closed or self._queue is None:
                return
            target = self._enqueued_count
        deadline = time.monotonic() + 2.0
        with self._flush_cond:
            while self._handled_count < target:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    break
                self._flush_cond.wait(timeout=rem)

    def close(self) -> None:
        """Idempotently drain queue, stop background worker, and close file handle."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            q = self._queue
            worker = self._worker
            self._queue = None
            self._worker = None

        if q is not None:
            try:
                q.put(None)
            except Exception:
                pass
        if worker is not None:
            try:
                worker.join(timeout=2.0)
            except Exception:
                pass
        with self._lock:
            fp = self._fp
            self._fp = None
            if fp is not None:
                try:
                    fp.flush()
                    fp.close()
                except Exception:
                    pass


__all__ = [
    "RuntimeFileLogger",
    "RuntimeLogLevel",
    "resolve_diagnostics_dir",
    "resolve_runtime_log_dir",
]
