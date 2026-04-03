"""
monitor.py - System monitoring utilities for VoIP Tool
"""
import subprocess
import platform
import psutil
import socket
import datetime

IS_WINDOWS = platform.system() == "Windows"


def check_service_status(service_name="asterisk"):
    """Check if a VoIP service is running."""
    try:
        if IS_WINDOWS:
            result = subprocess.run(
                ["sc", "query", service_name],
                capture_output=True, text=True, timeout=5
            )
            if "RUNNING" in result.stdout:
                return {"status": "running", "message": f"Service '{service_name}' is RUNNING", "ok": True}
            elif "STOPPED" in result.stdout:
                return {"status": "stopped", "message": f"Service '{service_name}' is STOPPED", "ok": False}
            else:
                return {"status": "not_found", "message": f"Service '{service_name}' not found (simulated)", "ok": False}
        else:
            result = subprocess.run(
                ["systemctl", "is-active", service_name],
                capture_output=True, text=True, timeout=5
            )
            is_active = result.stdout.strip() == "active"
            return {
                "status": result.stdout.strip(),
                "message": f"Service '{service_name}' is {result.stdout.strip().upper()}",
                "ok": is_active
            }
    except Exception as e:
        return {"status": "error", "message": f"Cannot check service: {str(e)}", "ok": False}


def ping_host(host="8.8.8.8", count=2):
    """Ping a host and return results."""
    try:
        flag = "-n" if IS_WINDOWS else "-c"
        result = subprocess.run(
            ["ping", flag, str(count), host],
            capture_output=True, text=True, timeout=10
        )
        success = result.returncode == 0
        # Extract stats line
        lines = result.stdout.strip().splitlines()
        stats = ""
        for line in lines:
            if "ms" in line.lower() or "packets" in line.lower() or "transmitted" in line.lower():
                stats = line.strip()
                break
        if not stats and lines:
            stats = lines[-1]
        return {
            "host": host,
            "reachable": success,
            "message": f"{'✔ Reachable' if success else '✘ Unreachable'}: {host}",
            "stats": stats,
            "ok": success
        }
    except subprocess.TimeoutExpired:
        return {"host": host, "reachable": False, "message": f"Timeout pinging {host}", "stats": "", "ok": False}
    except Exception as e:
        return {"host": host, "reachable": False, "message": str(e), "stats": "", "ok": False}


def get_system_stats():
    """Return CPU, memory, disk, and uptime stats."""
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/") if not IS_WINDOWS else psutil.disk_usage("C:\\")
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.datetime.now() - boot_time
    hours, remainder = divmod(int(uptime.total_seconds()), 3600)
    minutes, _ = divmod(remainder, 60)

    return {
        "cpu_percent": cpu,
        "cpu_status": "critical" if cpu > 85 else ("warning" if cpu > 65 else "ok"),
        "memory_percent": mem.percent,
        "memory_used_gb": round(mem.used / (1024 ** 3), 2),
        "memory_total_gb": round(mem.total / (1024 ** 3), 2),
        "memory_status": "critical" if mem.percent > 90 else ("warning" if mem.percent > 75 else "ok"),
        "disk_percent": disk.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_status": "critical" if disk.percent > 90 else ("warning" if disk.percent > 75 else "ok"),
        "uptime": f"{hours}h {minutes}m",
        "hostname": socket.gethostname(),
        "os": platform.system() + " " + platform.release(),
    }


def restart_service(service_name="asterisk"):
    """Attempt to restart a VoIP service."""
    try:
        if IS_WINDOWS:
            result = subprocess.run(
                ["sc", "start", service_name],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 or "START_PENDING" in result.stdout or "RUNNING" in result.stdout:
                return {"success": True, "message": f"Service '{service_name}' start command sent successfully."}
            else:
                return {"success": False, "message": f"Could not start '{service_name}': {result.stderr or result.stdout}"}
        else:
            result = subprocess.run(
                ["sudo", "systemctl", "restart", service_name],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                return {"success": True, "message": f"Service '{service_name}' restarted successfully."}
            else:
                return {"success": False, "message": f"Restart failed: {result.stderr}"}
    except Exception as e:
        return {"success": False, "message": f"Error: {str(e)}"}


def get_active_connections():
    """Get active network connections count."""
    try:
        conns = psutil.net_connections()
        established = [c for c in conns if c.status == "ESTABLISHED"]
        listening = [c for c in conns if c.status == "LISTEN"]
        return {
            "total": len(conns),
            "established": len(established),
            "listening": len(listening),
        }
    except Exception:
        return {"total": 0, "established": 0, "listening": 0}


def get_network_io():
    """Get network I/O stats."""
    try:
        io = psutil.net_io_counters()
        return {
            "bytes_sent_mb": round(io.bytes_sent / (1024 ** 2), 2),
            "bytes_recv_mb": round(io.bytes_recv / (1024 ** 2), 2),
            "packets_sent": io.packets_sent,
            "packets_recv": io.packets_recv,
        }
    except Exception:
        return {"bytes_sent_mb": 0, "bytes_recv_mb": 0, "packets_sent": 0, "packets_recv": 0}
