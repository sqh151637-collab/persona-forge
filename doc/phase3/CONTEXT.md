# Phase 3 Context — `us-oracle` (Read-Only Inspection)

Inspected on: **2026-12-22 23:22 UTC+8** (`2026-12-22 15:22 UTC`)

## 1. Host Snapshot (`ubuntu@129.146.113.81`)
- **Architecture / Kernel**: `aarch64` (ARM64), `Linux 5.15.0-1081-oracle #87~20.04.1-Ubuntu SMP`
- **Host OS**: `Ubuntu 20.04.6 LTS (focal)` (host glibc 2.31)
- **System Time & NTP**: `Etc/UTC`, `System clock synchronized: yes`, `NTP service: active` (**DO NOT MODIFY**)
- **Memory**: `11 GiB` total, `3.4 GiB` used, `7.9 GiB` available, `0 B` swap
- **Disk (`/` & `/opt`)**: `97 GiB` total, `43 GiB` used, `54 GiB` available (`45%`)
- **Docker**: `Docker 28.1.1`, `Docker Compose v2.35.1`; user `ubuntu` is in `docker` group (`998`)
- **Ports**: `8787` and `35000-35999` are **FREE**
- **Target Directory**: `/opt/persona-forge` does **not** exist yet (`/opt` is writable)

## 2. Existing Production Services (16 Running Containers — ZERO-TOUCH)
`cpa`, `openbot-openbot-1`, `cpa-manager-plus`, `sms-wallet-hnw2ivp4`, `redis`, `postgres`, `new-api`, `sms-platform-dev-db`, `nginx`, `company-sites`, `promptlib`, `nezha-dashboard`, `senbreath-redis`, `senbreath-mysql`, `senbreath-web`, `senbreath-api`.

## 3. Gaps & Riskiest Unknown
- **Host OS glibc gap**: Ubuntu 20.04 host has glibc 2.31 and older Python, whereas modern Chromium/Firefox ARM64 builds (Clearcote 151 / Camoucat 159) expect glibc >= 2.35 and Python >= 3.11.
  - **Mitigation**: Run `persona-forge` inside an isolated `python:3.13-slim-bookworm` (Debian 12 ARM64, glibc 2.36) Docker container under `/opt/persona-forge`.
- **Riskiest unknown**: Native `linux/arm64` browser binary availability & headless launch stability inside the ARM64 container for both Clearcote (`linux-arm64`) and Camoucat (`lin.arm64`), plus memory footprint on a 2C/12G VM with 0 swap.
  - **Mitigation**: Enforce `PERSONA_FORGE_MAX_CONCURRENT=2`, container `mem_limit: 4g`, `shm_size: 1gb`, and test both engines immediately upon container boot.
