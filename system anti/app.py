"""
app.py - VoIP System Monitoring & Troubleshooting Tool (Flask)
"""
from flask import Flask, render_template, jsonify, request
from monitor import (
    check_service_status,
    ping_host,
    get_system_stats,
    restart_service,
    get_active_connections,
    get_network_io,
)
from log_analyzer import analyze_logs
import datetime

app = Flask(__name__)

VOIP_SERVICE_NAME = "asterisk"  # Change to your VoIP service name
PING_TARGETS = [
    {"name": "Google DNS", "host": "8.8.8.8"},
    {"name": "Cloudflare DNS", "host": "1.1.1.1"},
    {"name": "Local Gateway", "host": "192.168.1.1"},
]


@app.route("/")
def dashboard():
    """Main dashboard page."""
    return render_template("index.html", service_name=VOIP_SERVICE_NAME)


@app.route("/api/status")
def api_status():
    """Return full system status as JSON."""
    stats = get_system_stats()
    service = check_service_status(VOIP_SERVICE_NAME)
    connections = get_active_connections()
    network_io = get_network_io()
    ping_results = [
        {**ping_host(t["host"]), "name": t["name"]}
        for t in PING_TARGETS
    ]
    network_ok = any(p["ok"] for p in ping_results)
    has_alerts = (
        not service["ok"]
        or not network_ok
        or stats["cpu_status"] == "critical"
        or stats["memory_status"] == "critical"
    )
    return jsonify({
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "service": service,
        "stats": stats,
        "ping": ping_results,
        "connections": connections,
        "network_io": network_io,
        "has_alerts": has_alerts,
        "overall_health": "critical" if has_alerts else "healthy",
    })


@app.route("/api/logs")
def api_logs():
    """Return parsed log analysis as JSON."""
    result = analyze_logs()
    return jsonify(result)


@app.route("/api/restart", methods=["POST"])
def api_restart():
    """Restart the VoIP service."""
    data = request.get_json(silent=True) or {}
    service = data.get("service", VOIP_SERVICE_NAME)
    result = restart_service(service)
    result["timestamp"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return jsonify(result)


@app.route("/api/ping")
def api_ping():
    """Ping a specific host."""
    host = request.args.get("host", "8.8.8.8")
    result = ping_host(host)
    return jsonify(result)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("\n VoIP System Monitoring Tool")
    print("=" * 40)
    print("  Open: http://127.0.0.1:5000")
    print("=" * 40 + "\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
