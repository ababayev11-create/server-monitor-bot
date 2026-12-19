import os
import time

import psutil


def host_path(path, host_root):
    if not host_root:
        return path
    return os.path.join(host_root, path.lstrip("/"))


def cpu_percent():
    return psutil.cpu_percent(interval=1)


def ram():
    m = psutil.virtual_memory()
    return {"percent": m.percent, "used": m.total - m.available, "total": m.total}


def swap():
    s = psutil.swap_memory()
    return {"percent": s.percent, "used": s.used, "total": s.total}


def disks(paths, host_root):
    result = []
    for path in paths:
        real = host_path(path, host_root)
        if not os.path.exists(real):
            continue
        u = psutil.disk_usage(real)
        result.append({"path": path, "percent": u.percent, "used": u.used, "total": u.total, "free": u.free})
    return result


def uptime_seconds():
    return int(time.time() - psutil.boot_time())


def load_avg():
    return os.getloadavg()


def network():
    n = psutil.net_io_counters()
    return {"sent": n.bytes_sent, "recv": n.bytes_recv}


def top_processes(limit=5):
    procs = list(psutil.process_iter(["pid", "name"]))
    for p in procs:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(0.5)
    rows = []
    for p in procs:
        try:
            rows.append({
                "pid": p.pid,
                "name": p.info["name"] or "?",
                "cpu": p.cpu_percent(None),
                "mem": p.memory_percent(),
            })
        except psutil.Error:
            pass
    rows.sort(key=lambda r: (r["cpu"], r["mem"]), reverse=True)
    return rows[:limit]


def snapshot(paths, host_root):
    return {
        "cpu": cpu_percent(),
        "cores": psutil.cpu_count(),
        "ram": ram(),
        "swap": swap(),
        "disks": disks(paths, host_root),
        "uptime": uptime_seconds(),
        "load": load_avg(),
    }
