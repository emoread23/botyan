"""Gemini wrapper for JSON generation with retries and partial-JSON salvage."""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import google.generativeai as genai
from google.api_core import exceptions as gcore_exc

from .config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)

_configured = False


def _configure() -> None:
    global _configured
    if _configured:
        return
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    genai.configure(api_key=GEMINI_API_KEY)
    _configured = True


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text.strip())
    return text.strip()


def _try_salvage_json(text: str) -> Any:
    """Attempt to parse JSON; if truncated, try progressively trimming until valid."""
    text = _strip_code_fence(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Attempt 1: trim to last complete object/array balance
    last_brace = text.rfind("}")
    last_bracket = text.rfind("]")
    end_idx = max(last_brace, last_bracket)
    if end_idx > 0:
        candidate = text[: end_idx + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Attempt 2: greedy bracket balancing — count and close missing brackets
    candidate = text
    # Drop trailing partial token (after last quote/brace/bracket)
    for stop_char in ("}", "]", "\""):
        idx = candidate.rfind(stop_char)
        if idx > 0:
            candidate = candidate[: idx + 1]
            break

    # If unmatched quote, drop everything after last balanced close first.
    # Quote trimming may remove brackets/braces, so recount AFTER trimming.
    quote_count = candidate.count('"') - candidate.count('\\"')
    if quote_count % 2 == 1:
        last_quote = candidate.rfind('"')
        if last_quote > 0:
            candidate = candidate[:last_quote]

    open_braces = candidate.count("{")
    close_braces = candidate.count("}")
    open_brackets = candidate.count("[")
    close_brackets = candidate.count("]")

    candidate = candidate.rstrip(",\n\t ")
    candidate = candidate + "]" * (open_brackets - close_brackets)
    candidate = candidate + "}" * (open_braces - close_braces)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise exc


def gen_json(
    prompt: str,
    *,
    system_instruction: str | None = None,
    max_output_tokens: int = 16384,
    temperature: float = 0.7,
    retries: int = 3,
) -> Any:
    """Call Gemini and parse the response as JSON. Retries on JSON parse errors."""
    _configure()

    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL,
        system_instruction=system_instruction,
        generation_config={
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
            "response_mime_type": "application/json",
        },
    )

    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = model.generate_content(prompt)
            text = response.text or ""
            return _try_salvage_json(text)
        except json.JSONDecodeError as exc:
            last_err = exc
            logger.warning("JSON parse failed (attempt %s/%s): %s", attempt + 1, retries + 1, exc)
            if attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
        except gcore_exc.ResourceExhausted as exc:
            last_err = exc
            wait = 35.0
            logger.warning("Gemini quota exhausted (attempt %s/%s) — waiting %ss", attempt + 1, retries + 1, wait)
            if attempt < retries:
                time.sleep(wait)
                continue
        except Exception as exc:
            last_err = exc
            logger.warning("Gemini call failed (attempt %s/%s): %s", attempt + 1, retries + 1, exc)
            if attempt < retries:
                time.sleep(3.0 * (attempt + 1))
                continue

    raise RuntimeError(f"Gemini JSON generation failed after {retries + 1} attempts: {last_err}")


def gen_text(
    prompt: str,
    *,
    system_instruction: str | None = None,
    max_output_tokens: int = 8192,
    temperature: float = 0.7,
    retries: int = 2,
) -> str:
    """Call Gemini and return plain text."""
    _configure()
    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL,
        system_instruction=system_instruction,
        generation_config={
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        },
    )
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = model.generate_content(prompt)
            return (response.text or "").strip()
        except gcore_exc.ResourceExhausted as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(35.0)
                continue
        except Exception as exc:
            last_err = exc
            logger.warning("Gemini text call failed (attempt %s): %s", attempt + 1, exc)
            if attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
    raise RuntimeError(f"Gemini text generation failed: {last_err}")
