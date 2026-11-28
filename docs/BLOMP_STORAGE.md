# Blomp object storage integration

## Verified object

- Provider: Blomp S3-compatible object storage
- Endpoint: `https://storage.blomp.com`
- Region: `us-east-1`
- Addressing: path-style
- Bucket: `karjr002-at-gmail.com`
- Object key: `varma maruthuvam.pdf`
- Size: 24,806,439 bytes
- SHA-256 verified against the Supabase Storage original: `9674f404708feffc076713c7687a59ad52e068d3849bd992bad7dcbb0516dd08`

## Supabase Edge Functions

- `blomp-connectivity-test`: read-only bucket, object metadata and listing checks.
- `blomp-verify-textbook`: downloads the Blomp object and the Supabase original in memory and compares byte length and SHA-256.
- `blomp-textbook-download-url`: accepts POST JSON `{"objectKey":"varma maruthuvam.pdf"}`, requires a valid Supabase user JWT, and returns a five-minute signed GET URL.

Blomp credentials remain only in Supabase Edge Function secrets. Never put S3 credentials in browser code, Git, or Vercel environment variables.

## Web API proxy

`POST /api/knowledge/download` forwards the caller's Supabase bearer token to the Edge Function. It requires these web deployment environment variables:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`

Request body:
```json
{"objectKey":"varma maruthuvam.pdf"}
```

The proxy does not accept unauthenticated requests and does not expose Blomp credentials. The caller must supply a valid Supabase access token in the Authorization header.

## Rollout safety

The Supabase Storage original is intentionally retained. Do not delete it until the deployed application has successfully obtained and used a signed Blomp URL in an authenticated end-to-end test. OCR pages, chunks, embeddings, and source metadata remain in PostgreSQL.
