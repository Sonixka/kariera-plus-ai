import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY nebyl nalezen v souboru .env")

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(
        timeout=90_000,
        retry_options=types.HttpRetryOptions(attempts=1),
    ),
)

GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")


def ask_ai(
    prompt: str,
    response_json_schema: dict | None = None,
    max_output_tokens: int = 3072,
    thinking_level: types.ThinkingLevel = types.ThinkingLevel.MINIMAL,
    response_mime_type: str = "application/json",
) -> str:

    max_retries = 4
    last_error: Exception | None = None

    retryable_errors = (
        "408",
        "429",
        "500",
        "502",
        "503",
        "504",
        "UNAVAILABLE",
        "RESOURCE_EXHAUSTED",
        "DEADLINE_EXCEEDED",
        "TIMEOUT",
        "TIMED OUT",
    )
    model_unavailable_errors = ("404", "NOT_FOUND", "NOT FOUND")

    for model in GEMINI_MODELS:
        for attempt in range(max_retries):
            try:
                start_time = time.perf_counter()

                config_options = {
                    "automatic_function_calling":
                        types.AutomaticFunctionCallingConfig(disable=True),
                    "response_mime_type": response_mime_type,
                    "max_output_tokens": max_output_tokens,
                    "thinking_config": types.ThinkingConfig(
                        thinking_level=thinking_level
                    ),
                }

                if response_json_schema is not None:
                    config_options["response_json_schema"] = response_json_schema

                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_options),
                )

                elapsed_time = time.perf_counter() - start_time

                print(f"GEMINI MODEL: {model}")
                print(f"GEMINI DOBA ODPOVĚDI: {elapsed_time:.2f} s")

                if not response.candidates:
                    raise RuntimeError("Gemini nevrátil žádný výsledek.")

                candidate = response.candidates[0]
                finish_reason = candidate.finish_reason

                print("GEMINI FINISH REASON:", finish_reason)

                usage = response.usage_metadata

                if usage:
                    print(
                        "GEMINI TOKENY:",
                        {
                            "vstup": usage.prompt_token_count,
                            "výstup": usage.candidates_token_count,
                            "uvažování": usage.thoughts_token_count,
                            "celkem": usage.total_token_count,
                        },
                    )

                if finish_reason and "MAX_TOKENS" in str(finish_reason):
                    raise RuntimeError(
                        "Gemini nedokončilo odpověď. "
                        "Byl překročen limit výstupních tokenů."
                    )

                if response.text is None or not response.text.strip():
                    raise RuntimeError(
                        "Gemini nevrátilo žádnou textovou odpověď."
                    )

                return response.text

            except Exception as error:
                last_error = error
                error_message = str(error).upper()

                if (
                    model != GEMINI_MODELS[-1]
                    and any(
                        marker in error_message
                        for marker in model_unavailable_errors
                    )
                ):
                    print(
                        f"Model {model} není dostupný. "
                        "Zkouším záložní model."
                    )
                    break

                should_retry = any(
                    marker in error_message
                    for marker in retryable_errors
                )

                if should_retry:
                    if attempt < max_retries - 1:
                        wait_seconds = 1.5 * (attempt + 1)
                        print(
                            f"Dočasná chyba Gemini ({model}): {error}. "
                            f"Opakuji požadavek za {wait_seconds} sekundy."
                        )
                        time.sleep(wait_seconds)
                        continue

                    print(
                        f"Model {model} není dostupný. "
                        "Zkouším záložní model."
                    )
                    break

                print("CHYBA GEMINI API:", error)

                raise RuntimeError(
                    f"Gemini API selhalo: {error}"
                ) from error

    raise RuntimeError(
        f"Gemini API selhalo po opakovaných pokusech: {last_error}"
    )