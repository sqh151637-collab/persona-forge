from __future__ import annotations

import logging
import os

import httpx

from persona_forge.identity.catalog import COUNTRY_DEFAULT_LOCALE
from persona_forge.models import GeoIPResult
from persona_forge.proxy.relay import LocalProxyRelay, UpstreamProxy

logger = logging.getLogger("persona_forge.proxy.probe")

DEFAULT_GEOIP_URL = "http://ip-api.com/json/?fields=status,message,country,countryCode,regionName,city,timezone,query"


async def probe_proxy_geoip(
    upstream: UpstreamProxy,
    profile_id: str,
    probe_url: str | None = None,
    timeout: float = 8.0,
) -> GeoIPResult:
    """Probe exit IP and GeoIP metadata strictly through a temporary fail-closed local relay."""
    target_url = probe_url or os.environ.get("PERSONA_FORGE_GEOIP_URL") or DEFAULT_GEOIP_URL
    relay = LocalProxyRelay(upstream=upstream, profile_id=profile_id, connect_timeout=timeout)
    await relay.start()
    try:
        async with httpx.AsyncClient(
            proxy=relay.local_url,
            timeout=timeout,
            trust_env=False,
        ) as client:
            resp = await client.get(target_url)
            resp.raise_for_status()
            data = resp.json()

        exit_ip = data.get("query") or data.get("ip")
        country_code = (data.get("countryCode") or data.get("country_code") or "").upper() or None
        tz = data.get("timezone")
        suggested_locale = data.get("locale")
        if not suggested_locale and country_code and country_code in COUNTRY_DEFAULT_LOCALE:
            default_tz, default_loc = COUNTRY_DEFAULT_LOCALE[country_code]
            suggested_locale = default_loc
            tz = tz or default_tz

        return GeoIPResult(
            ok=True,
            exit_ip=exit_ip,
            country_code=country_code,
            country_name=data.get("country") or data.get("country_name"),
            region=data.get("regionName") or data.get("region"),
            city=data.get("city"),
            suggested_timezone=tz,
            suggested_locale=suggested_locale,
            source=target_url.split("/")[2] if "://" in target_url else "custom",
        )
    except Exception as exc:
        logger.warning("GeoIP probe failed for profile=%s: %s", profile_id, type(exc).__name__)
        return GeoIPResult(
            ok=False,
            source="probe-error",
            error=f"Proxy probe failed (fail-closed): {type(exc).__name__}",
        )
    finally:
        await relay.stop()
