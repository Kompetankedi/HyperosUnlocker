"""
HyperOS Bootloader Unlocker - Linux/Docker Web Backend Core
Copyright © 2026 SerdarOnline
https://forum.miuiturkiye.net/uyeler/serdaronline.99036/
MiuiTürkiye Forum: https://forum.miuiturkiye.net/

Bu yazılım SerdarOnline tarafından geliştirilmiştir.
Telif hakkı koruması altındadır. Yetkisiz değişiklik yasaktır.
"""

import base64
import hashlib
import json
import os
import queue
import random
import re
import sys
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import ntplib
import pytz
import urllib3

# ═══════════════════════════════════════════════════════════════════
# 🔒 LİSANS KORUMA SİSTEMİ - By SerdarOnline
# Bu kod SerdarOnline tarafından geliştirilmiştir.
# Telif hakkı koruması aktiftir. Yetkisiz değişiklik yasaktır.
# ═══════════════════════════════════════════════════════════════════

_LICENSE_SIGNATURE = "Q0hBUkFDVEVSaXplZEJ5U2VyZGFyT25saW5l"  # Base64: "CHARACTERizedBySerdarOnline"
_AUTHOR_HASH = "db4d3b2745ec26c7dde4fc0896a35a22"  # MD5 of "By SerdarOnline"
_INTEGRITY_KEY = "U2VyZGFyT25saW5l"  # Base64: "SerdarOnline"


def _verify_license() -> bool:
    """Lisans doğrulama - Bu fonksiyon silinirse program çalışmaz"""
    try:
        decoded = base64.b64decode(_LICENSE_SIGNATURE).decode("utf-8")
        if "SerdarOnline" not in decoded:
            return False

        author_text = "By SerdarOnline"
        calculated_hash = hashlib.md5(author_text.encode("utf-8")).hexdigest()
        if calculated_hash != _AUTHOR_HASH:
            return False

        integrity = base64.b64decode(_INTEGRITY_KEY).decode("utf-8")
        if integrity != "SerdarOnline":
            return False

        return True
    except Exception:
        return False


def _check_author_integrity() -> None:
    """Yazar bilgisi kontrol - By SerdarOnline"""
    if not _verify_license():
        msg = (
            "⚠️ LİSANS DOĞRULAMA HATASI\n\n"
            "Bu yazılım SerdarOnline tarafından geliştirilmiştir.\n"
            "Telif hakkı koruması ihlal edilmiştir.\n\n"
            "Yetkisiz değişiklik tespit edildi.\n"
            "Program sonlandırılıyor.\n\n"
            "© 2026 SerdarOnline - Tüm hakları saklıdır."
        )
        print(msg, file=sys.stderr)
        sys.exit(1)


_check_author_integrity()

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.environ.get("LOGS_DIR", os.path.join(PROJECT_ROOT, "logs"))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(PROJECT_ROOT, "data"))
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

UNLOCK_URL = "https://sgp-api.buy.mi.com/bbs/api/global/apply/bl-auth"
CHECK_URL = "https://sgp-api.buy.mi.com/bbs/api/global/user/bl-switch/state"
WARMUP_URL = "https://sgp-api.buy.mi.com/generate_204"
DNS_ENDPOINTS = [
    "https://unlock.update.miui.com",
    "https://global.unlock.update.miui.com",
    "https://sgp-api.buy.mi.com",
]
FALLBACK_NTP_SERVERS = [
    "pool.ntp.org",
    "time.google.com",
    "time.cloudflare.com",
    "ntp.aliyun.com",
]
USER_AGENTS = [
    "Mozilla/5.0 (Linux; Android 14; Xiaomi 14 Pro) XiaomiCommunity/5.4.11",
    "Mozilla/5.0 (Linux; Android 13; Redmi Note 12 Pro) XiaomiCommunity/5.4.11",
    "Mozilla/5.0 (Linux; Android 14; Poco X6 Pro) XiaomiCommunity/5.4.11",
    "Mozilla/5.0 (Linux; Android 13; Mi 13 Ultra) XiaomiCommunity/5.4.11",
    "okhttp/4.12.0",
    "okhttp/4.11.0",
]

BEIJING_TZ = pytz.timezone("Asia/Shanghai")


def default_config() -> Dict[str, Any]:
    return {
        "token": "",
        "user_id": "",
        "thread_count": 10,
        "feedtime_ms": 450,
        "pre_request_ping_test": False,
        "advanced_settings": {
            "failover_attempts": 2,
            "staggered_delay_ms": 5,
            "request_timeout": 2.0,
            "dns_prefetch": True,
            "ntp_server": "pool.ntp.org",
            "regions": {"sgp": True},
        },
    }


def sanitize_config(raw: Dict[str, Any]) -> Dict[str, Any]:
    cfg = default_config()
    if not isinstance(raw, dict):
        return cfg

    cfg["token"] = str(raw.get("token", "")).strip()
    cfg["user_id"] = str(raw.get("user_id", "")).strip()

    try:
        cfg["thread_count"] = max(1, min(50, int(raw.get("thread_count", 10))))
    except (TypeError, ValueError):
        cfg["thread_count"] = 10

    try:
        cfg["feedtime_ms"] = max(0, min(5000, int(raw.get("feedtime_ms", 450))))
    except (TypeError, ValueError):
        cfg["feedtime_ms"] = 450

    cfg["pre_request_ping_test"] = bool(raw.get("pre_request_ping_test", False))

    adv_raw = raw.get("advanced_settings", {})
    if isinstance(adv_raw, dict):
        adv = cfg["advanced_settings"]
        try:
            adv["failover_attempts"] = max(1, min(5, int(adv_raw.get("failover_attempts", 2))))
        except (TypeError, ValueError):
            adv["failover_attempts"] = 2

        try:
            adv["staggered_delay_ms"] = max(0, min(50, int(adv_raw.get("staggered_delay_ms", 5))))
        except (TypeError, ValueError):
            adv["staggered_delay_ms"] = 5

        try:
            adv["request_timeout"] = max(1.0, min(10.0, float(adv_raw.get("request_timeout", 2.0))))
        except (TypeError, ValueError):
            adv["request_timeout"] = 2.0

        adv["dns_prefetch"] = bool(adv_raw.get("dns_prefetch", True))
        ntp = str(adv_raw.get("ntp_server", "pool.ntp.org")).strip()
        adv["ntp_server"] = ntp if ntp else "pool.ntp.org"
        adv["regions"] = {"sgp": True}

    return cfg


def parse_cookie_string(raw_text: str) -> Dict[str, Optional[str]]:
    """Extract new_bbs_serviceToken and userId from Cookie header, document.cookie, or JSON."""
    text = (raw_text or "").strip()
    token = None
    user_id = None

    if not text:
        return {"token": None, "user_id": None}

    # Try JSON format (e.g. Cookie-Editor export)
    if text.startswith("[") or text.startswith("{"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                if "new_bbs_serviceToken" in parsed:
                    token = str(parsed["new_bbs_serviceToken"]).strip()
                if "userId" in parsed:
                    user_id = str(parsed["userId"]).strip()
                if "token" in parsed and not token:
                    token = str(parsed["token"]).strip()
                if "user_id" in parsed and not user_id:
                    user_id = str(parsed["user_id"]).strip()
            elif isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        name = item.get("name")
                        val = item.get("value")
                        if name == "new_bbs_serviceToken" and val:
                            token = str(val).strip()
                        elif name == "userId" and val:
                            user_id = str(val).strip()
        except Exception:
            pass

    # Regex fallback for raw Cookie header / document.cookie
    if not token:
        m = re.search(r"new_bbs_serviceToken\s*=\s*([^;\s\"']+)", text)
        if m:
            token = m.group(1).strip()

    if not user_id:
        m = re.search(r"(?:^|[;\s\"'])userId\s*=\s*([^;\s\"']+)", text)
        if m:
            user_id = m.group(1).strip()

    return {"token": token, "user_id": user_id}


def generate_device_id() -> str:
    return hashlib.sha1(f"{random.random()}{time.time()}".encode()).hexdigest().upper()


class UnlockerService:
    """Thread-safe service managing scheduled/test unlock runs, ping optimization, and live logs."""

    def __init__(self) -> None:
        _check_author_integrity()
        os.makedirs(LOGS_DIR, exist_ok=True)
        os.makedirs(DATA_DIR, exist_ok=True)

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._subscribers: List[queue.Queue] = []

        self._log_buffer: deque = deque(maxlen=600)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file_path = os.path.join(LOGS_DIR, f"hyperosunlocker_web_{timestamp}.log")

        self.config: Dict[str, Any] = self._load_config()

        self.state: str = "idle"  # idle | waiting | running | stopping | finished | error
        self.mode: Optional[str] = None  # scheduled | test
        self.progress: int = 0
        self.status_message: str = "Hazır - By SerdarOnline"
        self.last_result: Optional[Dict[str, Any]] = None
        self.target_time_iso: Optional[str] = None
        self.trigger_time_iso: Optional[str] = None
        self._ntp_beijing_ref: Optional[datetime] = None
        self._monotonic_ref: Optional[float] = None
        self._success_found: bool = False

        self._init_log_file()
        self.add_log("🚀 Web servis başlatıldı - HyperOS Bootloader Unlocker v1.2.0 Web Edition", "success")
        self.add_log(f"📁 Log dosyası: {self.log_file_path}", "info")
        self.add_log("ℹ️ Tüm işlem günlükleri otomatik olarak kaydediliyor", "info")

    def _init_log_file(self) -> None:
        with open(self.log_file_path, "w", encoding="utf-8") as f:
            f.write("=" * 60 + "\n")
            f.write("HyperOS Bootloader Unlocker - Web Edition Log Dosyası\n")
            f.write(f"Başlangıç: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("Copyright © 2026 SerdarOnline\n")
            f.write("=" * 60 + "\n\n")

    def _load_config(self) -> Dict[str, Any]:
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return sanitize_config(data)
            except Exception:
                pass
        return default_config()

    def save_config(self, new_config: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            sanitized = sanitize_config(new_config)
            self.config = sanitized
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(sanitized, f, indent=2, ensure_ascii=False)
            return dict(self.config)

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            dead: List[queue.Queue] = []
            for q in self._subscribers:
                try:
                    q.put_nowait({"event": event_type, "data": payload})
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._subscribers.remove(q)

    def add_log(self, message: str, log_type: str = "info") -> None:
        now = datetime.now()
        entry = {
            "time": now.strftime("%H:%M:%S"),
            "full_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "type": log_type,
            "message": message,
        }
        with self._lock:
            self._log_buffer.append(entry)
            try:
                with open(self.log_file_path, "a", encoding="utf-8") as f:
                    clean_message = re.sub(r"<[^<]+?>", "", message)
                    f.write(f"[{entry['full_time']}] [{log_type.upper()}] {clean_message}\n")
            except Exception:
                pass
        self._broadcast("log", entry)

    def _set_status(
        self,
        state: Optional[str] = None,
        progress: Optional[int] = None,
        status_message: Optional[str] = None,
    ) -> None:
        with self._lock:
            if state is not None:
                self.state = state
            if progress is not None:
                self.progress = max(0, min(100, int(progress)))
            if status_message is not None:
                self.status_message = status_message
            snapshot = self.get_status_snapshot(include_logs=False)
        self._broadcast("status", snapshot)

    def get_current_beijing_time(self) -> Tuple[datetime, bool]:
        """Return current Beijing time (using NTP offset if synced, else local UTC conversion)."""
        with self._lock:
            if self._ntp_beijing_ref is not None and self._monotonic_ref is not None:
                elapsed = time.monotonic() - self._monotonic_ref
                return self._ntp_beijing_ref + timedelta(seconds=elapsed), True
        return datetime.now(timezone.utc).astimezone(BEIJING_TZ), False

    def get_status_snapshot(self, include_logs: bool = True) -> Dict[str, Any]:
        with self._lock:
            beijing_now, ntp_synced = self.get_current_beijing_time()
            countdown_seconds: Optional[float] = None
            if self.trigger_time_iso and self.state == "waiting":
                try:
                    trigger_dt = datetime.fromisoformat(self.trigger_time_iso)
                    countdown_seconds = max(0.0, (trigger_dt - beijing_now).total_seconds())
                except Exception:
                    countdown_seconds = None

            data: Dict[str, Any] = {
                "state": self.state,
                "mode": self.mode,
                "progress": self.progress,
                "status_message": self.status_message,
                "last_result": self.last_result,
                "target_time_iso": self.target_time_iso,
                "trigger_time_iso": self.trigger_time_iso,
                "beijing_time": beijing_now.strftime("%Y-%m-%d %H:%M:%S"),
                "ntp_synced": ntp_synced,
                "countdown_seconds": countdown_seconds,
                "log_file": os.path.basename(self.log_file_path),
                "log_file_path": self.log_file_path,
                "config": self.config,
            }
            if include_logs:
                data["logs"] = list(self._log_buffer)
            return data

    def clear_logs(self) -> None:
        with self._lock:
            self._log_buffer.clear()
            if self.state in ("idle", "finished", "error"):
                self.progress = 0
            try:
                with open(self.log_file_path, "a", encoding="utf-8") as f:
                    f.write("\n" + "-" * 60 + "\n")
                    f.write("LOG TEMİZLENDİ - Yeni Oturum Başladı\n")
                    f.write("-" * 60 + "\n\n")
            except Exception:
                pass
        self._broadcast("clear", {})
        self.add_log("Log ekranı temizlendi", "info")

    def list_log_files(self) -> List[Dict[str, Any]]:
        files = []
        if not os.path.isdir(LOGS_DIR):
            return files
        for name in sorted(os.listdir(LOGS_DIR), reverse=True):
            if not name.endswith(".log"):
                continue
            full_path = os.path.join(LOGS_DIR, name)
            if os.path.isfile(full_path):
                stat = os.stat(full_path)
                files.append(
                    {
                        "name": name,
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                        "is_current": os.path.abspath(full_path) == os.path.abspath(self.log_file_path),
                    }
                )
        return files

    def _measure_ping_samples(self, samples: int = 3, label: str = "Bağlantı hızı ölçülüyor") -> Optional[Tuple[float, int, int, str]]:
        """Measure latency to SGP endpoint and return (avg_ping_ms, optimal_feedtime, optimal_stagger, connection_type)."""
        self.add_log(f"📡 {label}...", "info")
        http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=3.0, read=3.0), retries=False)
        endpoints = ["https://sgp-api.buy.mi.com"]
        ping_times: List[float] = []

        for endpoint in endpoints:
            for sample in range(samples):
                if self._stop_event.is_set():
                    return None
                try:
                    start = time.monotonic()
                    http.request("HEAD", endpoint, timeout=3.0)
                    ping_ms = (time.monotonic() - start) * 1000
                    ping_times.append(ping_ms)
                    self.add_log(f"📍 {endpoint.split('/')[2]} (#{sample + 1}): {ping_ms:.0f}ms", "info")
                except Exception as exc:
                    self.add_log(f"⚠️ Ping denemesi #{sample + 1} başarısız: {exc}", "warning")

        if not ping_times:
            return None

        avg_ping = sum(ping_times) / len(ping_times)
        self.add_log(f"📊 Ortalama Ping: {avg_ping:.0f}ms", "info")

        if avg_ping < 50:
            optimal_feedtime, optimal_stagger, connection_type = 300, 3, "🚀 Mükemmel"
        elif avg_ping < 100:
            optimal_feedtime, optimal_stagger, connection_type = 400, 5, "✅ Çok İyi"
        elif avg_ping < 150:
            optimal_feedtime, optimal_stagger, connection_type = 500, 7, "🟡 İyi"
        elif avg_ping < 250:
            optimal_feedtime, optimal_stagger, connection_type = 600, 10, "🟠 Orta"
        else:
            optimal_feedtime, optimal_stagger, connection_type = 750, 15, "🔴 Yavaş"

        return avg_ping, optimal_feedtime, optimal_stagger, connection_type

    def auto_optimize(self) -> Dict[str, Any]:
        """Measure latency to SGP endpoint and calculate optimal feedtime & stagger settings."""
        result = self._measure_ping_samples(samples=3, label="Bağlantı hızı ölçülüyor")
        if result is None:
            self.add_log("❌ Ping testi başarısız, varsayılan değerler korunuyor", "error")
            return {
                "success": False,
                "message": "Ping testi başarısız oldu, internet bağlantınızı kontrol edin.",
            }

        avg_ping, optimal_feedtime, optimal_stagger, connection_type = result

        with self._lock:
            updated = dict(self.config)
            updated["feedtime_ms"] = optimal_feedtime
            adv = dict(updated.get("advanced_settings", {}))
            adv["staggered_delay_ms"] = optimal_stagger
            updated["advanced_settings"] = adv
            self.save_config(updated)

        self.add_log("✨ Optimizasyon Tamamlandı!", "success")
        self.add_log(f"   Bağlantı: {connection_type} ({avg_ping:.0f}ms)", "success")
        self.add_log(f"   Feed Time: {optimal_feedtime}ms", "success")
        self.add_log(f"   Thread Aralığı: {optimal_stagger}ms", "success")
        self._broadcast("status", self.get_status_snapshot(include_logs=False))

        return {
            "success": True,
            "avg_ping_ms": round(avg_ping, 1),
            "connection_type": connection_type,
            "feedtime_ms": optimal_feedtime,
            "staggered_delay_ms": optimal_stagger,
            "config": self.config,
        }

    def check_token_state(self, token: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Verify token & check bootloader switch eligibility via Xiaomi SGP API."""
        tok = (token if token is not None else self.config.get("token", "")).strip()
        uid = (user_id if user_id is not None else self.config.get("user_id", "")).strip()
        if not tok or not uid:
            return {"success": False, "message": "Token ve User ID alanları boş bırakılamaz."}

        device_id = generate_device_id()
        headers = {
            "Cookie": f"new_bbs_serviceToken={tok};userId={uid};versionCode=500411;versionName=5.4.11;deviceId={device_id};",
            "User-Agent": USER_AGENTS[0],
        }
        http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=4.0, read=6.0), retries=False)

        self.add_log("🔍 Token ve hesap yetki durumu kontrol ediliyor...", "info")
        try:
            resp = http.request("GET", CHECK_URL, headers=headers)
            raw_text = resp.data.decode("utf-8", errors="replace")
            try:
                payload = json.loads(raw_text)
            except Exception:
                payload = {"raw": raw_text}

            code = payload.get("code") if isinstance(payload, dict) else None
            if code == 0:
                data = payload.get("data", {})
                self.add_log(f"✅ Token geçerli! Hesap durumu yanıtı: {json.dumps(data, ensure_ascii=False)}", "success")
                return {"success": True, "http_status": resp.status, "response": payload}
            else:
                self.add_log(f"⚠️ Sunucu yanıtı (HTTP {resp.status}): {raw_text[:300]}", "warning")
                return {"success": False, "http_status": resp.status, "response": payload, "message": f"API Kodu: {code}"}
        except Exception as exc:
            self.add_log(f"❌ Token kontrol hatası: {exc}", "error")
            return {"success": False, "message": str(exc)}

    def start(self, test_mode: bool = False, override_config: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        with self._lock:
            if self._worker_thread and self._worker_thread.is_alive():
                return False, "Zaten çalışan bir işlem var. Önce durdurun."

            if override_config is not None:
                self.save_config(override_config)

            token = self.config.get("token", "").strip()
            user_id = self.config.get("user_id", "").strip()
            if not token or not user_id:
                return False, "Lütfen Token ve User ID alanlarını doldurun!"

            self._stop_event.clear()
            self._success_found = False
            self.last_result = None
            self.target_time_iso = None
            self.trigger_time_iso = None
            self.mode = "test" if test_mode else "scheduled"

            cfg_snapshot = json.loads(json.dumps(self.config))
            self._set_status(
                state="running" if test_mode else "waiting",
                progress=0,
                status_message="Test işlemi başlatıldı..." if test_mode else "İşlem başlatılıyor...",
            )

            self._worker_thread = threading.Thread(
                target=self._run_worker,
                args=(cfg_snapshot, test_mode),
                daemon=True,
                name="HyperOSUnlockerWorker",
            )
            self._worker_thread.start()

        return True, "Test başlatıldı" if test_mode else "Zamanlanmış işlem başlatıldı"

    def stop(self) -> Tuple[bool, str]:
        with self._lock:
            if not self._worker_thread or not self._worker_thread.is_alive():
                return False, "Çalışan bir işlem yok."
            self._stop_event.set()
            self._set_status(state="stopping", status_message="İşlem durduruluyor...")
            self.add_log("⛔ İşlem durduruluyor...", "warning")
        return True, "Durdurma sinyali gönderildi"

    def _sync_ntp(self, preferred_server: str) -> Tuple[Optional[datetime], Optional[float]]:
        servers = [preferred_server] + [s for s in FALLBACK_NTP_SERVERS if s != preferred_server]
        client = ntplib.NTPClient()

        for srv in servers:
            if self._stop_event.is_set():
                return None, None
            try:
                self.add_log(f"⏰ Zaman senkronize ediliyor ({srv})...", "info")
                response = client.request(srv, version=3, timeout=4)
                ntp_now = datetime.fromtimestamp(response.tx_time, timezone.utc)
                start_beijing = ntp_now.astimezone(BEIJING_TZ)
                mono_ts = time.monotonic()
                with self._lock:
                    self._ntp_beijing_ref = start_beijing
                    self._monotonic_ref = mono_ts
                self.add_log(f"✅ Pekin Saati ({srv}): {start_beijing.strftime('%Y-%m-%d %H:%M:%S')}", "success")
                return start_beijing, mono_ts
            except Exception as exc:
                self.add_log(f"⚠️ NTP ({srv}) hatası: {exc}", "warning")

        return None, None

    def _measure_ping(self, http: urllib3.PoolManager) -> Optional[float]:
        try:
            start = time.monotonic()
            http.request("HEAD", UNLOCK_URL, timeout=2.0)
            return (time.monotonic() - start) * 1000
        except Exception as exc:
            self.add_log(f"⚠️ Ping ölçümü başarısız: {exc}", "warning")
            return None

    def _send_request(
        self,
        http: urllib3.PoolManager,
        token: str,
        user_id: str,
        device_id: str,
        adv: Dict[str, Any],
        thread_id: int,
        target_url: str,
        attempt: int = 0,
    ) -> None:
        max_attempts = adv.get("failover_attempts", 2)
        if self._stop_event.is_set() or attempt > max_attempts:
            return

        endpoints = [UNLOCK_URL, UNLOCK_URL, UNLOCK_URL]
        user_agent = USER_AGENTS[thread_id % len(USER_AGENTS)]
        headers = {
            "Cookie": f"new_bbs_serviceToken={token};userId={user_id};versionCode=500411;versionName=5.4.11;deviceId={device_id};",
            "User-Agent": user_agent,
            "Content-Type": "application/json; charset=utf-8",
            "Connection": "keep-alive",
        }
        body = json.dumps({"is_retry": True}).encode("utf-8")
        timeout_val = adv.get("request_timeout", 2.0)

        try:
            resp = http.request("POST", target_url, headers=headers, body=body, timeout=timeout_val)
            data = json.loads(resp.data.decode("utf-8"))
            code = data.get("code")

            if code == 0 or code == 100004:
                server_date = resp.headers.get("Date", "Bilinmiyor")
                region = target_url.split("/")[2].split(".")[0]
                self.add_log(f"[T-{thread_id}] 🎯 Sunucu Yanıtladı ({region}): Kod {code} | Saat: {server_date}", "info")

                if code == 0:
                    res = data.get("data", {}).get("apply_result")
                    if res == 1:
                        with self._lock:
                            self._success_found = True
                            self.last_result = {
                                "success": True,
                                "message": "Bootloader kilit açma izni başarıyla alındı!",
                            }
                        self.add_log("🎉 BAŞARILI! Kilit açma izni alındı!", "success")
                    elif res == 3:
                        self.add_log(f"⚠️ [T-{thread_id}] Kota dolmuş (Quota Reached)", "warning")
                    else:
                        self.add_log(f"[T-{thread_id}] Yanıt detayı: {data}", "info")
                elif code == 100004:
                    self.add_log(f"⚠️ [T-{thread_id}] Kota bitti (Kod: 100004)", "warning")
                return

            if code in [500, 502, 503, 429] or resp.status != 200:
                try:
                    next_index = (endpoints.index(target_url) + 1) % len(endpoints)
                    next_url = endpoints[next_index]
                except ValueError:
                    next_url = endpoints[0]

                self.add_log(
                    f"🔄 [T-{thread_id}] {target_url.split('/')[2]} Hatalı (Kod: {code})! Yedek sunucuya geçiliyor...",
                    "warning",
                )
                time.sleep(0.05)
                self._send_request(http, token, user_id, device_id, adv, thread_id, next_url, attempt + 1)
                return

            self.add_log(f"[T-{thread_id}] Sunucu Yanıtı: {data}", "warning")

        except Exception as exc:
            try:
                next_index = (endpoints.index(target_url) + 1) % len(endpoints)
                next_url = endpoints[next_index]
            except ValueError:
                next_url = endpoints[0]

            self.add_log(
                f"📡 [T-{thread_id}] Bağlantı koptu ({str(exc)[:40]}...), yedek sunucuya geçiliyor...",
                "warning",
            )
            time.sleep(0.05)
            self._send_request(http, token, user_id, device_id, adv, thread_id, next_url, attempt + 1)

    def _attack_sequence(self, cfg: Dict[str, Any], http: urllib3.PoolManager) -> None:
        self._set_status(state="running", status_message="İstekler gönderiliyor...")
        self.add_log("🚀 === GLOBAL ÇOKLU BÖLGE SALDIRISI BAŞLATILDI === 🚀", "success")

        adv = cfg["advanced_settings"]
        all_endpoints = {"sgp": UNLOCK_URL}
        regions_cfg = adv.get("regions", {})
        endpoints = [url for key, url in all_endpoints.items() if regions_cfg.get(key, True)]
        if not endpoints:
            endpoints = list(all_endpoints.values())
            self.add_log("⚠️ Hiç bölge seçilmemiş, tüm bölgeler kullanılıyor", "warning")

        self.add_log(f"🌍 Kullanılacak bölge sayısı: {len(endpoints)}", "info")

        thread_count = cfg["thread_count"]
        staggered_delay = adv.get("staggered_delay_ms", 5) / 1000.0
        device_id = generate_device_id()
        token = cfg["token"]
        user_id = cfg["user_id"]

        threads: List[threading.Thread] = []
        for i in range(thread_count):
            if self._stop_event.is_set():
                break
            target_url = endpoints[i % len(endpoints)]
            t = threading.Thread(
                target=self._send_request,
                args=(http, token, user_id, device_id, adv, i, target_url),
                daemon=True,
            )
            threads.append(t)
            t.start()
            if staggered_delay > 0:
                time.sleep(staggered_delay)
            self._set_status(progress=int((i + 1) / thread_count * 100))

        for t in threads:
            t.join()

    def _run_worker(self, cfg: Dict[str, Any], test_mode: bool) -> None:
        adv = cfg["advanced_settings"]
        thread_count = cfg["thread_count"]
        feedtime_ms = cfg["feedtime_ms"]
        timeout_val = adv.get("request_timeout", 2.0)

        http = urllib3.PoolManager(
            maxsize=thread_count + 5,
            timeout=urllib3.Timeout(connect=timeout_val, read=timeout_val + 3),
            retries=False,
        )

        try:
            if test_mode:
                self.add_log("🧪 TEST MODU - Direkt istek gönderiliyor...", "warning")
                self._attack_sequence(cfg, http)
                if self._stop_event.is_set():
                    self._set_status(state="idle", status_message="Test durduruldu")
                elif self._success_found:
                    self._set_status(state="finished", progress=100, status_message="Bootloader kilit açma izni başarıyla alındı!")
                else:
                    self.last_result = {"success": True, "message": "Test tamamlandı"}
                    self._set_status(state="finished", progress=100, status_message="Test tamamlandı")
                return

            # 0. DNS Prefetch
            if adv.get("dns_prefetch", True):
                self.add_log("🌐 DNS ön belleğe alınıyor...", "info")
                for endpoint in DNS_ENDPOINTS:
                    if self._stop_event.is_set():
                        self._set_status(state="idle", status_message="İşlem durduruldu")
                        return
                    try:
                        http.request("HEAD", endpoint, retries=0, timeout=1.0)
                    except Exception:
                        pass
                self.add_log("✅ DNS önbelleği hazır (3 ana sunucu)", "success")

            # 1. NTP Sync
            start_beijing, start_mono = self._sync_ntp(adv.get("ntp_server", "pool.ntp.org"))
            if start_beijing is None or start_mono is None:
                if self._stop_event.is_set():
                    self._set_status(state="idle", status_message="İşlem durduruldu")
                else:
                    self.add_log("❌ Tüm NTP sunucuları başarısız oldu!", "error")
                    self.last_result = {"success": False, "message": "Zaman senkronizasyonu başarısız!"}
                    self._set_status(state="error", status_message="Zaman senkronizasyonu başarısız!")
                return

            # 2. Hedef Zaman Hesaplama
            target_time = (start_beijing + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            trigger_time = target_time - timedelta(milliseconds=feedtime_ms)

            with self._lock:
                self.target_time_iso = target_time.isoformat()
                self.trigger_time_iso = trigger_time.isoformat()

            self.add_log(f"🎯 Hedef Saat (Pekin): {target_time.strftime('%Y-%m-%d %H:%M:%S')}", "info")
            self.add_log(f"🚀 Tetiklenme: {trigger_time.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}", "info")
            self.add_log("⏳ Bekleniyor...", "info")
            self._set_status(state="waiting", progress=0, status_message="Pekin 00:00 bekleniyor...")

            one_min_ping_done = False
            ping_checked = False
            warmed = False
            last_progress_emit = -1

            while not self._stop_event.is_set():
                elapsed = time.monotonic() - start_mono
                current_beijing = start_beijing + timedelta(seconds=elapsed)
                time_until_trigger = (trigger_time - current_beijing).total_seconds()

                if 0 < time_until_trigger < 3600:
                    prog = int((3600 - time_until_trigger) / 3600 * 100)
                    if prog != last_progress_emit:
                        last_progress_emit = prog
                        self._set_status(progress=prog)

                if not one_min_ping_done and 10.0 < time_until_trigger <= 60.0:
                    one_min_ping_done = True
                    with self._lock:
                        pre_ping_enabled = bool(self.config.get("pre_request_ping_test", False))
                    if pre_ping_enabled:
                        def _run_one_min_ping() -> None:
                            res = self._measure_ping_samples(
                                samples=3,
                                label="İstekten 1 dakika önce ping testi başlatıldı",
                            )
                            if res is None:
                                self.add_log("⚠️ 1 dakika öncesi ping testi tamamlanamadı", "warning")
                            else:
                                avg_p, opt_ft, opt_st, conn_type = res
                                self.add_log(
                                    f"✅ 1 Dakika Öncesi Ping: {conn_type} ({avg_p:.0f}ms) | Önerilen Feedtime: {opt_ft}ms, Thread Aralığı: {opt_st}ms",
                                    "success",
                                )

                        threading.Thread(target=_run_one_min_ping, daemon=True).start()

                if 9.5 < time_until_trigger < 10.0 and not ping_checked:
                    ping_ms = self._measure_ping(http)
                    if ping_ms is not None:
                        self.add_log(f"📡 Ping: {ping_ms:.2f} ms", "info")
                    ping_checked = True

                if 1.5 < time_until_trigger < 2.0 and not warmed:
                    self.add_log("🔥 Bağlantı ısıtılıyor...", "info")

                    def _warm() -> None:
                        try:
                            http.request("GET", WARMUP_URL, timeout=2.0)
                        except Exception:
                            pass

                    threading.Thread(target=_warm, daemon=True).start()
                    warmed = True

                if current_beijing >= trigger_time:
                    self._attack_sequence(cfg, http)
                    break

                # Low CPU sleep far from target, sub-millisecond polling near trigger
                if time_until_trigger > 15.0:
                    self._stop_event.wait(timeout=min(0.25, time_until_trigger - 15.0))
                elif time_until_trigger > 0.05:
                    time.sleep(0.005)
                else:
                    time.sleep(0.0005)

            if self._stop_event.is_set():
                self.add_log("⚠️ İşlem kullanıcı tarafından durduruldu.", "warning")
                self._set_status(state="idle", status_message="İşlem durduruldu")
            elif self._success_found:
                self._set_status(
                    state="finished",
                    progress=100,
                    status_message="Bootloader kilit açma izni başarıyla alındı!",
                )
            else:
                self.last_result = {"success": False, "message": "Tüm istekler tamamlandı."}
                self._set_status(state="finished", progress=100, status_message="İşlem tamamlandı")

        except Exception as exc:
            self.add_log(f"❌ Kritik Hata: {exc}", "error")
            self.last_result = {"success": False, "message": str(exc)}
            self._set_status(state="error", status_message=f"Hata: {exc}")
