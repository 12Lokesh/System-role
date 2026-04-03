"""
log_analyzer.py - Log reading and error/warning extraction for VoIP Tool
"""
import os
import re
import platform
import datetime
from collections import defaultdict

IS_WINDOWS = platform.system() == "Windows"

# Simulated demo log entries for Windows/demo environments
DEMO_LOG_LINES = """[2026-04-02 10:01:23] INFO  :: SIP registration successful for peer 1001
[2026-04-02 10:02:44] INFO  :: New SIP call from 1001 to 1002
[2026-04-02 10:03:10] WARNING :: High latency detected on SIP trunk (320ms)
[2026-04-02 10:04:55] ERROR :: SIP timeout - peer 1003 not responding
[2026-04-02 10:05:12] INFO  :: Call completed: 1001 -> 1002, duration: 68s
[2026-04-02 10:06:30] ERROR :: RTP audio stream lost for call ID 4421
[2026-04-02 10:07:00] WARNING :: Codec negotiation failed, falling back to G.711
[2026-04-02 10:08:14] INFO  :: SIP registration successful for peer 1004
[2026-04-02 10:09:40] ERROR :: Authentication failed for peer 1005 (403 Forbidden)
[2026-04-02 10:10:05] INFO  :: SIP trunk ONLINE - connected to provider
[2026-04-02 10:11:22] WARNING :: Packet loss detected: 4.2% on eth0
[2026-04-02 10:12:00] ERROR :: SIP timeout - peer 1007 not responding
[2026-04-02 10:13:15] INFO  :: Reloading voip configurations
[2026-04-02 10:14:44] WARNING :: CPU usage spike during call processing (88%)
[2026-04-02 10:15:30] ERROR :: No audio path established for call 5523
[2026-04-02 10:16:00] INFO  :: Scheduled task: log rotation completed
[2026-04-02 10:17:20] INFO  :: SIP registration successful for peer 1008
[2026-04-02 10:18:50] ERROR :: DTMF relay failed for active call 6001
[2026-04-02 10:19:30] WARNING :: Network jitter above threshold: 45ms
[2026-04-02 10:20:00] INFO  :: System health check passed
"""

# Possible real log file paths on Linux for Asterisk VoIP
LINUX_LOG_PATHS = [
    "/var/log/asterisk/full",
    "/var/log/asterisk/messages",
    "/var/log/syslog",
    "/var/log/messages",
]


def _get_log_lines(max_lines=300):
    """Fetch log lines from real files or fallback to demo."""
    if IS_WINDOWS:
        return DEMO_LOG_LINES.strip().splitlines(), "demo"

    for path in LINUX_LOG_PATHS:
        if os.path.isfile(path):
            try:
                with open(path, "r", errors="replace") as f:
                    lines = f.readlines()
                return [l.rstrip() for l in lines[-max_lines:]], path
            except PermissionError:
                continue
    return DEMO_LOG_LINES.strip().splitlines(), "demo"


def analyze_logs():
    """Parse log lines and extract errors, warnings, and summary stats."""
    lines, source = _get_log_lines(300)

    errors = []
    warnings = []
    info_lines = []
    error_patterns = {
        "SIP Timeout": re.compile(r"sip timeout", re.IGNORECASE),
        "Auth Failure": re.compile(r"auth.*fail|403 forbidden|401 unauthorized", re.IGNORECASE),
        "No Audio": re.compile(r"no audio|rtp.*lost|audio.*path", re.IGNORECASE),
        "DTMF Fail": re.compile(r"dtmf.*fail", re.IGNORECASE),
        "Codec Issue": re.compile(r"codec.*fail|codec.*negotiation", re.IGNORECASE),
        "High Latency": re.compile(r"latency|jitter", re.IGNORECASE),
        "Packet Loss": re.compile(r"packet loss", re.IGNORECASE),
        "CPU Spike": re.compile(r"cpu.*spike|cpu.*usage", re.IGNORECASE),
    }

    category_counts = defaultdict(int)

    for line in lines:
        upper = line.upper()
        if "ERROR" in upper or "CRITICAL" in upper:
            entry = {"level": "ERROR", "message": line.strip()}
            for cat, pat in error_patterns.items():
                if pat.search(line):
                    entry["category"] = cat
                    category_counts[cat] += 1
                    break
            errors.append(entry)
        elif "WARNING" in upper or "WARN" in upper:
            entry = {"level": "WARNING", "message": line.strip()}
            for cat, pat in error_patterns.items():
                if pat.search(line):
                    entry["category"] = cat
                    category_counts[cat] += 1
                    break
            warnings.append(entry)
        elif "INFO" in upper:
            info_lines.append({"level": "INFO", "message": line.strip()})

    # All recent entries (last 50)
    all_recent = []
    for line in lines[-50:]:
        upper = line.upper()
        if "ERROR" in upper or "CRITICAL" in upper:
            all_recent.append({"level": "ERROR", "message": line.strip()})
        elif "WARNING" in upper or "WARN" in upper:
            all_recent.append({"level": "WARNING", "message": line.strip()})
        else:
            all_recent.append({"level": "INFO", "message": line.strip()})

    return {
        "source": source,
        "total_lines": len(lines),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "info_count": len(info_lines),
        "errors": errors[-20:],         # last 20 errors
        "warnings": warnings[-10:],     # last 10 warnings
        "recent": list(reversed(all_recent)),  # newest first
        "category_counts": dict(category_counts),
        "has_critical": len(errors) > 0,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
