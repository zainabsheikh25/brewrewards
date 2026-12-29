"""Penetration section: nmap scan of the intruder's IP (from the Doppelganger project).

Demo safety: only loopback and private (local network) addresses are ever scanned.
"""
from __future__ import annotations

import ipaddress
import os
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

SCAN_TIMEOUT = 240
NMAP_ARGS = ["-sT", "-sV", "--version-light", "-T4", "-Pn",
             "--top-ports", "1000", "--max-retries", "1", "--host-timeout", "200s"]
WINDOWS_PATHS = [r"C:\Program Files (x86)\Nmap\nmap.exe", r"C:\Program Files\Nmap\nmap.exe"]

RISKY_PORTS = {
    21: "FTP (often unencrypted)", 22: "SSH (remote login)", 23: "Telnet (unencrypted remote login)",
    135: "Windows RPC", 139: "NetBIOS", 445: "SMB file sharing (common attack target)",
    1433: "MS SQL Server", 3306: "MySQL database", 3389: "Remote Desktop (RDP)",
    5432: "PostgreSQL database", 5900: "VNC remote screen", 6379: "Redis (often unauthenticated)",
    27017: "MongoDB database",
}


def find_nmap() -> str | None:
    found = os.environ.get("NMAP_PATH") or shutil.which("nmap")
    if found:
        return found
    return next((p for p in WINDOWS_PATHS if os.path.isfile(p)), None)


def prepare(ip: str) -> dict:
    result = {"target": ip, "status": "running", "command": "", "ports": [], "flags": [],
              "summary_line": "", "raw_output": "", "error": None}
    if os.environ.get("VERCEL"):
        # Vercel cannot run nmap, so the hosted demo shows clearly labelled sample results.
        ports = [{"port": p, "protocol": "tcp", "service": n, "version": "sample"}
                 for p, n in ((135, "msrpc"), (139, "netbios-ssn"), (445, "microsoft-ds"), (3389, "ms-wbt-server"))]
        return {**result, "status": "done", "command": "simulated scan", "ports": ports,
                "flags": [f"Port {p['port']}: {RISKY_PORTS[p['port']]}" for p in ports],
                "summary_line": "SIMULATED RESULT (sample data). No packets were sent to this address.",
                "raw_output": "Simulated for the hosted demo."}
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return {**result, "status": "skipped", "error": f"'{ip}' is not a valid IP address."}
    if not (addr.is_loopback or addr.is_private) or addr.is_unspecified:
        return {**result, "status": "skipped",
                "error": "Demo mode only scans this computer or the local network."}
    if not find_nmap():
        return {**result, "status": "error",
                "error": "Nmap is not available here. Run the backend on your laptop with Nmap installed."}
    return result


def run(result: dict) -> dict:
    addr = ipaddress.ip_address(result["target"])
    xml_path = None
    started = time.time()
    try:
        fd, xml_path = tempfile.mkstemp(suffix=".xml")
        os.close(fd)
        cmd = [find_nmap()] + NMAP_ARGS + (["-6"] if addr.version == 6 else []) + ["-oN", "-", "-oX", xml_path, str(addr)]
        result["command"] = "nmap " + " ".join(cmd[1:])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=SCAN_TIMEOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        parsed = _parse(xml_path)
        result["raw_output"] = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 and not parsed["host_state"]:
            return {**result, "status": "error", "error": f"nmap exited with code {proc.returncode}."}
        n = len(parsed["ports"])
        return {**result, "status": "done", "ports": parsed["ports"],
                "flags": [f"Port {p['port']}: {RISKY_PORTS[p['port']]}" for p in parsed["ports"] if p["port"] in RISKY_PORTS],
                "summary_line": f"Host is {parsed['host_state'] or 'unknown'}; {n} open port(s) found in {time.time() - started:.0f}s."}
    except Exception as exc:  # a failed scan must never crash the app
        return {**result, "status": "error", "error": f"{type(exc).__name__}: {exc}"}
    finally:
        if xml_path and os.path.exists(xml_path):
            os.remove(xml_path)


def _parse(xml_path):
    out = {"host_state": None, "hostname": None, "ports": [], "extra": ""}
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, OSError):
        return out
    host = root.find("host")
    if host is None:
        return out
    st = host.find("status")
    out["host_state"] = st.get("state") if st is not None else None
    hn = host.find("hostnames/hostname")
    out["hostname"] = hn.get("name") if hn is not None else None
    extra = host.find("ports/extraports")
    if extra is not None:
        out["extra"] = f"{extra.get('count')} other ports {extra.get('state')}."
    for p in host.findall("ports/port"):
        state = p.find("state")
        if state is None or state.get("state") != "open":
            continue
        svc = p.find("service")
        version = " ".join(x for x in [svc.get("product", "") if svc is not None else "",
                                       svc.get("version", "") if svc is not None else "",
                                       svc.get("extrainfo", "") if svc is not None else ""] if x)
        out["ports"].append({
            "port": int(p.get("portid")), "protocol": p.get("protocol"),
            "service": svc.get("name", "unknown") if svc is not None else "unknown",
            "version": version,
        })
    out["ports"].sort(key=lambda x: x["port"])
    return out
