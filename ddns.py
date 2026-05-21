#!/usr/bin/env python3
"""
Dynamic DNS updater for Domeneshop (Domainnameshop) API.
Checks current public IP and updates DNS A records if the IP has changed.
"""

import configparser
import json
import logging
import sys
import urllib.request
import urllib.error
from base64 import b64encode
from pathlib import Path

CONFIG_FILE = Path(__file__).parent / "config.ini"
CACHE_FILE = Path(__file__).parent / "last_ip.txt"
API_BASE = "https://api.domeneshop.no/v0"

IP_SOURCES = [
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://api4.my-ip.io/ip",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("ddns")


def load_config():
    if not CONFIG_FILE.exists():
        log.error("Config file not found: %s", CONFIG_FILE)
        sys.exit(1)
    cfg = configparser.ConfigParser()
    cfg.read(CONFIG_FILE)
    return cfg["domeneshop"]


def get_public_ip():
    for url in IP_SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ddns-domeneshop/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                ip = resp.read().decode().strip()
                if ip:
                    return ip
        except Exception as e:
            log.debug("IP source %s failed: %s", url, e)
    log.error("All IP sources failed")
    sys.exit(1)


def read_cached_ip():
    if CACHE_FILE.exists():
        return CACHE_FILE.read_text().strip()
    return None


def write_cached_ip(ip):
    CACHE_FILE.write_text(ip)


def api_request(method, path, token, secret, body=None):
    creds = b64encode(f"{token}:{secret}".encode()).decode()
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Basic {creds}",
            "Content-Type": "application/json",
            "User-Agent": "ddns-domeneshop/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        body_text = e.read().decode()
        log.error("API error %s %s: %s", e.code, path, body_text)
        sys.exit(1)


def find_domain_id(token, secret, domain_name):
    domains = api_request("GET", "/domains", token, secret)
    for d in domains:
        if d["domain"] == domain_name:
            return d["id"]
    log.error("Domain '%s' not found. Available: %s",
              domain_name, [d["domain"] for d in domains])
    sys.exit(1)


def main():
    cfg = load_config()
    token = cfg["token"]
    secret = cfg["secret"]
    domain = cfg["domain"]
    hostnames = [h.strip() for h in cfg["hostnames"].split(",")]
    ttl = int(cfg.get("ttl", "300"))

    current_ip = get_public_ip()
    cached_ip = read_cached_ip()

    if current_ip == cached_ip:
        log.info("IP unchanged: %s", current_ip)
        return

    log.info("IP changed: %s -> %s", cached_ip or "none", current_ip)

    domain_id = find_domain_id(token, secret, domain)
    all_records = api_request("GET", f"/domains/{domain_id}/dns", token, secret)

    # Index A records by hostname for quick lookup
    a_records = {r["host"]: r for r in all_records if r["type"] == "A"}

    updated = 0
    for hostname in hostnames:
        record = a_records.get(hostname)
        if record is None:
            log.warning("No A record found for '%s.%s' — skipping", hostname, domain)
            continue
        if record["data"] == current_ip:
            log.info("%s.%s already up to date", hostname, domain)
            updated += 1
            continue
        api_request("PUT", f"/domains/{domain_id}/dns/{record['id']}", token, secret, {
            "type": "A",
            "host": hostname,
            "data": current_ip,
            "ttl": ttl,
        })
        log.info("Updated %s.%s -> %s", hostname, domain, current_ip)
        updated += 1

    if updated == len(hostnames):
        write_cached_ip(current_ip)


if __name__ == "__main__":
    main()
