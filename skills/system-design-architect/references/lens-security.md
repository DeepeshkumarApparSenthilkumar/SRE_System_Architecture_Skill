# Lens: Security and Trust Boundaries (`SE-*`)

**Question:** Who can perform which actions, and where does the system implicitly trust untrusted data?
**Skip when:** Pure offline library with no untrusted input and no sensitive/user data.

## Method
1. List every entry point from the System Map (HTTP/gRPC routes, webhooks, queues, scheduled jobs, CLI args, file uploads).
2. Classify each entry point's authentication and authorization enforcement.
3. Trace untrusted inputs from boundary to sink (SQL, shell, filesystem, URLs/SSRF, templates, deserialization).

## What to Look For
- **AuthN vs AuthZ gaps (BOLA/IDOR):** Endpoints checking identity (JWT/session) without verifying resource ownership or tenant isolation (`tenant_id` taken from request body instead of verified token).
- **Implicit internal trust:** Internal endpoints or headers (`X-Forwarded-For`, `X-User-Id`) trusted without signature, mTLS, or gateway validation.
- **Injection & SSRF:** String-interpolated SQL, `shell=True` subprocesses, unsafe YAML/pickle deserialization, user-supplied URLs fetched server-side without allowlist/private-IP blocking (SSRF).
- **File handling:** Unbounded upload size, missing MIME/content verification, `os.path.join` / `Path` without containment check (path traversal).
- **Secrets & sensitive data:** Hardcoded credentials, unignored `.env`/key files, PII/tokens leaked into logs, error responses, or URL query strings.
- **Token & webhook hygiene:** Missing webhook HMAC signature verification, JWT `alg=none` or missing expiry/audience checks, missing rate limits on auth endpoints.

## Secret-Safe Inspection Protocol
- **Never** open `.env`, `*.pem`, `*.key`, or credential files. Report only their existence and `.gitignore` status from `repo_scanner.py`.
- Always read config/CI/compose files through:
  `python3 <skill>/scripts/secret_safe_reader.py read <repo_root> <rel_path> --lines 1-120`
- To search for hardcoded secrets, use `--locations-only` so secret values never enter context:
  `python3 <skill>/scripts/secret_safe_reader.py search <repo_root> "<pattern>" --locations-only`
- Never quote or repeat any secret value in findings or reports. Cite `file:line` and describe in words.
