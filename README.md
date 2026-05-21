# ddns-domeneshop

Dynamic DNS updater for [Domeneshop](https://www.domeneshop.no) (Domainnameshop).
Checks your public IP every 15 minutes and updates DNS A records via the Domeneshop API if it has changed.

## Requirements

- Python 3 (stdlib only, no pip dependencies)
- systemd

## Setup

```bash
cp config.ini.example config.ini
nano config.ini   # fill in token, secret, domain, hostnames
```

Get your API credentials at: https://www.domeneshop.no/admin?action=api

## Install as a service

```bash
cp ddns-domeneshop.service /etc/systemd/system/
cp ddns-domeneshop.timer   /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ddns-domeneshop.timer
```

## Logs

```bash
journalctl -u ddns-domeneshop.service -f
```
