"""OpenRouter provider for run_loop.py (provider: openrouter), registered into the upstream dispatch at import.

Added 2026-12-09 when the direct Gemini key's prepaid credits ran out. OpenRouter's OpenAI-compatible
chat.completions endpoint serves google/gemini-3.6-flash at the same list price. The upstream "openai" adapter sends
no reasoning setting for non-OpenAI models, so this adapter passes OpenRouter's `reasoning: {effort}` to match the
`thinking` level of our direct-Gemini runs (medium). The mapping of OpenRouter effort to Gemini's thinking level is
OpenRouter's, so it is not guaranteed identical to the direct API: compare conditions run through the same route.

The key comes from the OPENROUTER_API_KEY environment variable; it is never written to disk by this code.
"""

import base64

from core import providers

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
EFFORT = {"off": None, "minimal": "low", "low": "low", "medium": "medium", "high": "high", "max": "high", "dynamic": None}


def _content(user_content):
    if isinstance(user_content, str):
        return user_content
    parts = []
    for p in user_content:
        if p.get("type") == "text":
            parts.append({"type": "text", "text": p["text"]})
        elif p.get("type") == "image":
            b64 = base64.b64encode(p["data"]).decode()
            parts.append({"type": "image_url", "image_url": {"url": f"data:{p.get('mime', 'image/png')};base64,{b64}"}})
    return parts


def call_openrouter(ctx, settings, system_prompt, user_content):
    kwargs = {"model": settings.model,
              "messages": [{"role": "system", "content": system_prompt},
                           {"role": "user", "content": _content(user_content)}],
              "max_tokens": settings.max_output_tokens}
    effort = EFFORT.get(str(settings.thinking), "medium")
    extra = {"usage": {"include": True}}
    if effort:
        extra["reasoning"] = {"effort": effort}
    if settings.temperature is not None:
        kwargs["temperature"] = settings.temperature
    resp = ctx["client"].chat.completions.create(extra_body=extra, **kwargs)
    text = resp.choices[0].message.content or ""
    u = getattr(resp, "usage", None)
    if u is None:
        return text, {"served_model": getattr(resp, "model", None)}
    out_d = getattr(u, "completion_tokens_details", None)
    reasoning = getattr(out_d, "reasoning_tokens", None) if out_d is not None else None
    in_d = getattr(u, "prompt_tokens_details", None)
    cached = (getattr(in_d, "cached_tokens", 0) or 0) if in_d is not None else 0
    prompt_tok = getattr(u, "prompt_tokens", 0) or 0
    completion = getattr(u, "completion_tokens", 0) or 0
    return text, {"input_tokens": prompt_tok - cached,
                  "output_tokens": completion - (reasoning or 0),
                  "thoughts_tokens": reasoning,
                  "served_model": getattr(resp, "model", None),
                  "total_tokens": getattr(u, "total_tokens", prompt_tok + completion),
                  "cache_read_tokens": cached,
                  "openrouter_cost_usd": getattr(u, "cost", None)}


def build_ctx(settings):
    import openai
    return {"client": openai.OpenAI(api_key=settings.api_key, base_url=OPENROUTER_BASE_URL)}


providers._PROVIDER_FUNCS["openrouter"] = call_openrouter
