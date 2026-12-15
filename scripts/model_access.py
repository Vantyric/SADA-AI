"""Inspect configured models. --check-account performs metadata GETs only."""

import argparse
import asyncio
import json
from time import time

import httpx

from ai.cost_policy import CLOUD_BLOCK, ZERO_COST
from ai.hybrid.config import load_settings
from ai.hybrid.engine import CLOUD
from ai.hybrid.providers import GOOGLE, OPENAI, ProviderError, Providers


async def metadata(providers, provider, model):
    root = OPENAI if provider == "openai" else f"{GOOGLE}/v1beta"
    try:
        obj = await providers._request(provider, f"{root}/models/{model}", method="GET")
        model_id = obj.get("id") if provider == "openai" else obj.get("name")
        return "listed" if model_id in (model, f"models/{model}") else "unexpected_metadata"
    except ProviderError as exc:
        return str(exc)
    except (httpx.HTTPError, TimeoutError, OSError, ValueError):
        return "metadata_unavailable"


async def openai_cost_access(clients):
    if not clients.settings.keys.get("openai"):
        return "key_missing"
    end = int(time())
    try:
        data = await clients._request(
            "openai",
            f"{OPENAI}/organization/costs",
            method="GET",
            params={"start_time": end - 86400, "end_time": end, "limit": 1},
        )
        return "readable" if isinstance(data.get("data"), list) else "unexpected_metadata"
    except ProviderError as exc:
        return str(exc)
    except (httpx.HTTPError, TimeoutError, OSError, ValueError):
        return "metadata_unavailable"


async def main(check, costs=False):
    settings = load_settings()
    clients = Providers(settings)
    report = {}
    for provider in CLOUD:
        configured = bool(settings.keys.get(provider))
        models = dict.fromkeys(clients.model(provider, t) for t in ("text", "asr", "tts"))
        for model in models:
            models[model] = (
                await metadata(clients, provider, model) if configured and check else "not_checked"
            )
        report[provider] = {"key_configured": configured, "models": models}
    account = {"settings_issue": settings.issue, "inference_requests": 0, "providers": report}
    if costs:
        account["account_limits"] = {
            "openai_admin_cost_access": await openai_cost_access(clients),
            "gemini_billing": "oauth_project_permission_required",
            "remaining_quotas": "not_disclosed_by_model_metadata",
        }
    print(json.dumps(account, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-account", action="store_true", help="Send authentication and model IDs only"
    )
    parser.add_argument(
        "--check-cost-access",
        action="store_true",
        help="Check OpenAI read-only cost endpoint access without logging amounts",
    )
    args = parser.parse_args()
    if ZERO_COST and args.check_account:
        parser.exit(1, CLOUD_BLOCK + ": remote metadata queries disabled in this edition.\n")
    if args.check_cost_access and not args.check_account:
        parser.error("--check-cost-access requires --check-account")
    asyncio.run(main(args.check_account, args.check_cost_access))
