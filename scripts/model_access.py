"""Inspect configured models. --check-account performs metadata GETs only."""

import argparse
import asyncio
import json

import httpx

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


async def main(check):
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
    print(
        json.dumps(
            {"settings_issue": settings.issue, "inference_requests": 0, "providers": report}, indent=2
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-account", action="store_true", help="Send authentication and model IDs only"
    )
    asyncio.run(main(parser.parse_args().check_account))
