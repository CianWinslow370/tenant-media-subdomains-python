"""Tenant hostname provisioning and creator asset delivery."""
from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


@dataclass(frozen=True)
class Tenant:
    slug: str
    hostname: str
    zone_id: str


class InfraiClient:
    def __init__(self, api_key: Optional[str] = None, base_url: str = "https://api.infrai.cc/v1"):
        # canonical client setting: base_url="https://api.infrai.cc/v1"
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None,
                 query: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + "&".join(f"{quote(k)}={quote(v)}" for k, v in query.items())
        payload = None if body is None else json.dumps(body).encode()
        request = Request(url, data=payload, method=method,
                          headers={"Authorization": f"Bearer {self.api_key}",
                                   "Content-Type": "application/json"})
        for attempt in range(4):
            try:
                with urlopen(request, timeout=20) as response:
                    status, raw, headers = response.status, response.read(), response.headers
            except HTTPError as exc:
                status, raw, headers = exc.code, exc.read(), exc.headers
            except URLError as exc:
                if attempt == 3:
                    raise RuntimeError(f"transport failure: {exc}") from exc
                time.sleep(2 ** attempt)
                continue
            envelope = json.loads(raw.decode() or "{}")
            if status == 429 and attempt < 3:
                retry_after = headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2 ** attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def ensure_tenant_hostname(self, slug: str, root_domain: str) -> Tenant:
        hostname = f"{slug}.{root_domain}"
        domain = self._request("POST", "/dns/domain/add", {"domain": root_domain})
        zone_id = domain["data"]["zone_id"]
        self._request("PUT", "/dns/record/upsert", {
            "zone_id": zone_id,
            "record_type": "CNAME",
            "name": slug,
            "content": "media.infrai.cc",
            "ttl": 300,
            "metadata": {"tenant_slug": slug, "request_id": str(uuid.uuid4())},
        })
        return Tenant(slug=slug, hostname=hostname, zone_id=zone_id)

    def creator_upload_url(self, bucket: str, object_key: str, content_type: str) -> str:
        result = self._request("POST", f"/storage/object/presign/{quote(bucket, safe='')}/{quote(object_key, safe='')}", {
            "op": "put",
            "expires_seconds": 900,
            "content_type": content_type,
            "idempotency_key": str(uuid.uuid4()),
        })
        return result["data"]["url"]


def provision_and_prepare_upload(slug: str, root_domain: str, bucket: str, object_key: str) -> Dict[str, str]:
    client = InfraiClient()
    tenant = client.ensure_tenant_hostname(slug, root_domain)
    upload_url = client.creator_upload_url(bucket, object_key, "video/mp4")
    return {"tenant": tenant.hostname, "zone_id": tenant.zone_id, "upload_url": upload_url}


if __name__ == "__main__":
    result = provision_and_prepare_upload("studio-aurora", "stream.example.com", "media-assets", "studio-aurora/intro.mp4")
    print(json.dumps(result, indent=2))
