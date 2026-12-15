"""Classify upstream failures without surfacing provider text or identifiers."""

import json
import math
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

OPENAI_BILLING = {
    "insufficient_quota": "quota_or_billing",
    "credit_balance_exhausted": "billing_required",
    "organization_usage_limit_exceeded": "spend_limit",
    "organization_spend_limit_exceeded": "spend_limit",
    "project_spend_limit_exceeded": "spend_limit",
    "api_key_spend_limit_exceeded": "spend_limit",
}
GOOGLE_REASONS = {
    "BILLING_DISABLED": "billing_required",
    "BILLING_NOT_CONFIGURED": "billing_required",
    "API_KEY_INVALID": "credentials",
    "API_KEY_SERVICE_BLOCKED": "endpoint_permission",
    "SERVICE_DISABLED": "endpoint_permission",
    "RATE_LIMIT_EXCEEDED": "rate_limited",
    "QUOTA_EXCEEDED": "quota_or_billing",
}


class ProviderError(Exception):
    """Stable public error code and optional numeric cooldown."""

    def __init__(self, code, retry_after=None):
        super().__init__(code)
        self.retry_after = retry_after


def retry_seconds(header, now=None):
    if not header or len(header) > 80:
        return None
    try:
        if header.isascii() and header.isdecimal():
            return max(1, min(int(header), 86_400))
        until = parsedate_to_datetime(header)
        if until.tzinfo is None:
            return None
        delta = (until - (now or datetime.now(UTC))).total_seconds()
        return max(1, min(math.ceil(delta), 86_400))
    except (TypeError, ValueError, OverflowError):
        return None


def _error_fields(raw):
    try:
        error = json.loads(raw).get("error", {})
        return error if isinstance(error, dict) else {}
    except (ValueError, TypeError, AttributeError, RecursionError, UnicodeError):
        return {}


def classify(provider, status, raw=b"", retry_header=None):
    err = _error_fields(raw)
    code = err.get("code")
    if provider == "openai" and type(code) is str:
        if code in OPENAI_BILLING and status in (402, 403, 429):
            return ProviderError(OPENAI_BILLING[code])
        if code == "insufficient_permissions" and status in (401, 403):
            return ProviderError("endpoint_permission")
    if provider == "gemini" and status in (400, 401, 402, 403, 429):
        detail = err.get("details")
        for item in detail if isinstance(detail, list) else []:
            if (
                not isinstance(item, dict)
                or item.get("@type") != "type.googleapis.com/google.rpc.ErrorInfo"
            ):
                continue
            reason = item.get("reason")
            if type(reason) is str and reason in GOOGLE_REASONS:
                return ProviderError(GOOGLE_REASONS[reason], retry_seconds(retry_header))
    return ProviderError(
        {
            400: "upstream_validation",
            401: "credentials",
            402: "billing_required",
            403: "credentials",
            404: "model_unavailable",
            408: "timeout",
            422: "upstream_validation",
            429: "rate_limited",
        }.get(status, "unavailable"),
        retry_seconds(retry_header),
    )
