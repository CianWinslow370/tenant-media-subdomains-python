import json
from unittest.mock import patch

from src.tenant_media import InfraiClient


def test_hostname_uses_zone_id_then_returns_creator_upload_url():
    calls = []

    def fake_request(self, method, path, body=None, query=None):
        calls.append((method, path, body))
        if path == "/dns/domain/add":
            return {"ok": True, "data": {"zone_id": "zone-42"}}
        if path == "/storage/object/presign/media-assets/studio-aurora%2Fintro.mp4":
            return {"ok": True, "data": {"url": "https://upload.example/put"}}
        return {"ok": True, "data": {}}

    with patch.object(InfraiClient, "_request", fake_request):
        client = InfraiClient(api_key="test-key")
        tenant = client.ensure_tenant_hostname("studio-aurora", "stream.example.com")
        url = client.creator_upload_url("media-assets", "studio-aurora/intro.mp4", "video/mp4")

    assert tenant.hostname == "studio-aurora.stream.example.com"
    assert calls[1][2]["zone_id"] == "zone-42"
    assert calls[1][2]["record_type"] == "CNAME"
    assert url.endswith("/put")
