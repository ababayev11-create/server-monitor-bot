from html import escape


def size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"
        n /= 1024


def bar(percent, width=10):
    filled = round(percent / 100 * width)
    return "▓" * filled + "░" * (width - filled)


def icon(percent, threshold):
    if percent >= threshold:
        return "🔴"
    if percent >= threshold - 15:
        return "🟡"
    return "🟢"


def duration(seconds):
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    parts = []
    if d:
        parts.append(f"{d} gün")
    if h:
        parts.append(f"{h} saat")
    parts.append(f"{m} dəq")
    return " ".join(parts)


def status(s, cfg):
    ram = s["ram"]
    lines = [
        f"🖥 <b>{escape(cfg.server_name)}</b> — vəziyyət",
        "",
        f"{icon(s['cpu'], cfg.cpu_threshold)} <b>CPU:</b> {bar(s['cpu'])} {s['cpu']:.0f}% ({s['cores']} nüvə)",
        f"{icon(ram['percent'], cfg.ram_threshold)} <b>RAM:</b> {bar(ram['percent'])} {ram['percent']:.0f}%"
        f" ({size(ram['used'])} / {size(ram['total'])})",
    ]
    for d in s["disks"]:
        lines.append(
            f"{icon(d['percent'], cfg.disk_threshold)} <b>Disk {escape(d['path'])}:</b> {bar(d['percent'])} "
            f"{d['percent']:.0f}% (boş: {size(d['free'])})"
        )
    l1, l5, l15 = s["load"]
    lines += [
        "",
        f"⏱ <b>Uptime:</b> {duration(s['uptime'])}",
        f"📈 <b>Load avg:</b> {l1:.2f} / {l5:.2f} / {l15:.2f}",
    ]
    return "\n".join(lines)


def disks(items, cfg):
    if not items:
        return "💾 Yoxlanacaq disk tapılmadı (DISK_PATHS-ə baxın)."
    lines = ["💾 <b>Disklər</b>", ""]
    for d in items:
        lines += [
            f"{icon(d['percent'], cfg.disk_threshold)} <b>{escape(d['path'])}</b>",
            f"   {bar(d['percent'])} {d['percent']:.1f}%",
            f"   İstifadə: {size(d['used'])} / {size(d['total'])} — boş: {size(d['free'])}",
        ]
    lines.append(f"\nXəbərdarlıq həddi: {cfg.disk_threshold:.0f}%")
    return "\n".join(lines)


def top(rows):
    lines = ["🔝 <b>Ən çox resurs işlədən proseslər</b>", "", "<pre>PID      CPU%   RAM%  AD"]
    for r in rows:
        lines.append(f"{r['pid']:<8} {r['cpu']:>5.1f} {r['mem']:>5.1f}  {escape(r['name'][:20])}")
    lines.append("</pre>")
    return "\n".join(lines)


def network(n, swap_info):
    return "\n".join([
        "🌐 <b>Şəbəkə (sistem açılandan bəri)</b>",
        "",
        f"⬆️ Göndərilib: {size(n['sent'])}",
        f"⬇️ Qəbul edilib: {size(n['recv'])}",
        "",
        f"🔄 <b>Swap:</b> {swap_info['percent']:.0f}% ({size(swap_info['used'])} / {size(swap_info['total'])})",
    ])


def alert_settings(cfg, manager, now):
    mute = "🔕 Səssizdir" if manager.is_muted(now) else "🔔 Aktivdir"
    active = ", ".join(sorted(manager.active)) or "yoxdur"
    return "\n".join([
        "🔔 <b>Xəbərdarlıq ayarları</b>",
        "",
        f"CPU həddi: {cfg.cpu_threshold:.0f}% (ardıcıl {cfg.cpu_consecutive} yoxlama)",
        f"RAM həddi: {cfg.ram_threshold:.0f}%",
        f"Disk həddi: {cfg.disk_threshold:.0f}%",
        f"Yoxlama intervalı: {cfg.check_interval} san",
        f"Təkrar xəbərdarlıq: {cfg.alert_cooldown // 60} dəq",
        f"Gündəlik hesabat: {escape(cfg.daily_report_time)}",
        "",
        f"Vəziyyət: {mute}",
        f"Hazırda aktiv problemlər: {escape(active)}",
    ])


NAMES = {"cpu": "CPU", "ram": "RAM"}


def label(key):
    if key.startswith("disk:"):
        return f"Disk {key[5:]}"
    return NAMES.get(key, key)


def alert(kind, key, value, threshold, server):
    name = escape(label(key))
    server = escape(server)
    if kind == "recovered":
        return f"✅ <b>{server}</b>: {name} normala qayıtdı — {value:.0f}%"
    prefix = "⚠️ <b>XƏBƏRDARLIQ</b>" if kind == "alert" else "⏰ <b>Hələ də problem var</b>"
    text = f"{prefix}\n<b>{server}</b>: {name} {value:.0f}% (hədd: {threshold:.0f}%)"
    if key.startswith("disk:"):
        text += "\n💡 Köhnə log-ları və lazımsız faylları təmizləyin."
    return text


HELP = """🤖 <b>Server Monitor Bot</b>

/status — CPU, RAM, disk, uptime
/disk — disklərin ətraflı vəziyyəti
/top — ən çox resurs işlədən proseslər
/net — şəbəkə trafiki və swap
/alerts — xəbərdarlıq ayarları
/mute 30 — xəbərdarlıqları 30 dəqiqə susdur
/unmute — xəbərdarlıqları yenidən aç
/menu — düyməli menyu

Bot hər dəqiqə serveri özü yoxlayır, problem olanda yazır."""
