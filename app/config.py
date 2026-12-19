import os
from dataclasses import dataclass


def _ids(value):
    return {int(x) for x in value.replace(" ", "").split(",") if x}


def _list(value):
    return [x.strip() for x in value.split(",") if x.strip()]


@dataclass(frozen=True)
class Config:
    token: str
    allowed_ids: frozenset
    alert_ids: frozenset
    server_name: str
    host_root: str
    disk_paths: tuple
    cpu_threshold: float
    ram_threshold: float
    disk_threshold: float
    check_interval: int
    cpu_consecutive: int
    alert_cooldown: int
    daily_report_time: str
    timezone: str


def load():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN təyin olunmayıb (.env faylına baxın)")
    allowed = _ids(os.getenv("ALLOWED_USER_IDS", ""))
    if not allowed:
        raise SystemExit("ALLOWED_USER_IDS boşdur (.env faylına baxın)")
    alert_ids = _ids(os.getenv("ALERT_CHAT_IDS", "")) or allowed
    return Config(
        token=token,
        allowed_ids=frozenset(allowed),
        alert_ids=frozenset(alert_ids),
        server_name=os.getenv("SERVER_NAME", "rhel-server"),
        host_root=os.getenv("HOST_ROOT", ""),
        disk_paths=tuple(_list(os.getenv("DISK_PATHS", "/"))),
        cpu_threshold=float(os.getenv("CPU_THRESHOLD", "85")),
        ram_threshold=float(os.getenv("RAM_THRESHOLD", "85")),
        disk_threshold=float(os.getenv("DISK_THRESHOLD", "80")),
        check_interval=int(os.getenv("CHECK_INTERVAL", "60")),
        cpu_consecutive=int(os.getenv("CPU_CONSECUTIVE", "3")),
        alert_cooldown=int(os.getenv("ALERT_COOLDOWN", "1800")),
        daily_report_time=os.getenv("DAILY_REPORT_TIME", "09:00"),
        timezone=os.getenv("TZ", "Asia/Baku"),
    )
