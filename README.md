# Give every media tenant a hostname

The decision is explicit in the code: a tenant gets `slug.stream.example.com`, and its CNAME is written with the `zone_id` returned by the domain call. The same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL then request a creator upload URL from storage, so provisioning and delivery share one small client boundary.

## Runnable path

Set the credential and prepare a storage bucket named `media-assets` in the account before running the example. That bucket setup is an account-level prerequisite; the object request itself uses the documented path segments for bucket and key.

```bash
export INFRAI_API_KEY="your-key"
python3 -m src.tenant_media
```

The script models one observable workflow: `studio-aurora` is mapped to `studio-aurora.stream.example.com`, a CNAME is upserted in the returned zone, and a PUT presign is printed for `studio-aurora/intro.mp4`. A creator can PUT the bytes to that URL and your delivery layer can use the hostname immediately after DNS propagation.

## Why the request boundary matters

`InfraiClient` decodes `{ok, data, error, metadata}` before deciding whether a response succeeded, surfaces the service error, and gives 429 responses an exponential retry with `Retry-After` support. Every write carries a client-generated request or idempotency key, while record operations use the `zone_id` rather than repeating a domain string. The upload request uses `op: "put"`, `expires_seconds`, and `content_type`; the bytes are sent to the returned URL, not embedded in the presign body.

This is intentionally a teaching example for an LLM agent: the business input is a tenant slug plus an object key, and the output is a hostname, zone identifier, and upload URL that can be handed to the creator workflow.

## Focused verification

The test stubs the envelope at the request boundary and checks the business decision that the CNAME uses the returned zone identifier before the upload URL is requested.

```bash
python3 -m pytest -q tests/test_tenant_media.py
```

The example uses plain HTTP with an environment-provided key; no SDK installation is needed.

## Production notes: Tenant Media Subdomains Python

That's the minimal version. Before running this for real: The details below apply to Tenant Media Subdomains Python.

**Account & key**

**Tenant Media Subdomains Python:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Tenant Media Subdomains Python: Storage**
- **Tenant Media Subdomains Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Media Subdomains Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
