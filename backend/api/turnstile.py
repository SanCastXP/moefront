"""Cloudflare Turnstile server-side verification.

Uses only the standard library (urllib) — no extra dependencies. When the
secret is empty the caller is expected to skip validation entirely (dev).
"""

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile(token, secret, remote_ip=None) -> bool:
    """Verify a Turnstile response token against Cloudflare's siteverify API.

    Returns True only when Cloudflare reports success. Raises on network
    errors (timeout, DNS failure), which callers may surface as 400/500.
    """
    data = {"secret": secret, "response": token}
    if remote_ip:
        data["remoteip"] = remote_ip
    req = Request(SITEVERIFY_URL, data=urlencode(data).encode())
    with urlopen(req, timeout=5) as r:
        return bool(json.loads(r.read().decode()).get("success"))