"""Strict, explicit private desktop profile (never a standard build input)."""
from __future__ import annotations

import ipaddress
import json
import tomllib
from pathlib import Path

PROFILE_NAME = "instructor_connection.toml"
CA_NAME = "instructor-ca.pem"


def read_profile(path: Path) -> dict:
    """Read only MySQL settings. Never include secret values in exceptions."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("Cannot read the private instructor connection file.") from None
    mysql = raw.get("mysql")
    allowed = {"host", "port", "user", "password", "database", "ssl_ca"}
    if set(raw) != {"mysql"} or not isinstance(mysql, dict) or set(mysql) - allowed:
        raise ValueError("Private profile must contain only the documented [mysql] fields.")
    values = {}
    for key in ("host", "user", "password", "database"):
        val = mysql.get(key)
        if (not isinstance(val, str) or not val.strip() or val.strip().startswith("REPLACE_")
                or len(val) > 1024 or any(ord(ch) < 32 or ord(ch) == 127 for ch in val)):
            raise ValueError(f"Private profile has an invalid or missing {key}.")
        values[key] = val if key == "password" else val.strip()
    host = values["host"]
    if any(ch.isspace() or ch in "/@:\\" for ch in host):
        raise ValueError("Use a remote database hostname or IPv4 address, without a URL or port.")
    if host.lower().rstrip(".") == "localhost" or host.lower().rstrip(".").endswith(".localhost"):
        raise ValueError("A private instructor build must target a shared database, not localhost.")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_loopback or ip.is_unspecified):
        raise ValueError("A private instructor build must target a shared database, not a local address.")
    if values["user"].lower().split("@", 1)[0] == "root":
        raise ValueError("Use a dedicated authorized non-root database account.")
    port = mysql.get("port", 3306)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Private profile port must be an integer from 1 to 65535.")
    values["port"] = port
    ca = mysql.get("ssl_ca", "")
    if not isinstance(ca, str):
        raise ValueError("Private profile ssl_ca must be a certificate path.")
    if ca:
        ca_path = Path(ca).expanduser()
        if not ca_path.is_absolute():
            ca_path = path.parent / ca_path
        try:
            cert = ca_path.read_bytes()
        except OSError:
            raise ValueError("The private profile CA certificate is missing or unreadable.") from None
        if b"PRIVATE KEY" in cert or b"-----BEGIN CERTIFICATE-----" not in cert:
            raise ValueError("ssl_ca must be a public PEM certificate, not a private key.")
        values["ssl_ca"] = str(ca_path.resolve())
    else:
        values["ssl_ca"] = ""
    return values


def profile_text(values: dict) -> str:
    """Serialize the allowlisted settings; CA is relative to the bundled profile."""
    lines = ["# PRIVATE instructor distribution: contains extractable DB credentials.", "[mysql]"]
    for key in ("host", "port", "user", "password", "database"):
        val = values[key]
        lines.append(f"{key} = {val if key == 'port' else json.dumps(val, ensure_ascii=False)}")
    if values.get("ssl_ca"):
        lines.append(f"ssl_ca = {json.dumps(CA_NAME)}")
    result = "\n".join(lines) + "\n"
    tomllib.loads(result)
    return result
