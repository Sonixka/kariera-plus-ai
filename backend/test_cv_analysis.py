import asyncio
import json
import os
import threading
import time
import unittest
from unittest.mock import patch

with patch.dict(
    os.environ,
    {
        "GEMINI_API_KEY": "test-api-key",
        "SECRET_KEY": "test-secret-key-with-at-least-32-bytes",
    },
):
    from backend.routers.cv import (
        build_cv_analysis_prompts,
        generate_cv_analysis_parts,
    )
    from backend.services.ai_service import GEMINI_MODELS, ask_ai


class TestCvAnalysisParts(unittest.TestCase):
    def test_analysis_prompt_is_divided_into_three_complete_groups(self):
        sections = "\n\n".join(
            f"## {number}. Sekce {number}\nObsah sekce {number}."
            for number in range(1, 10)
        )
        full_prompt = f"""
Úvodní instrukce.
VÝSTUP:
Výstupní instrukce.
PRAVIDLA PRO STRUKTUROVANÝ PROFIL:
Instrukce profilu.
PRAVIDLA PRO TEXTOVOU ANALÝZU:
Úvod analýzy.
{sections}
POŽADOVANÁ KVALITA:
Pravidla kvality.
TEXT ŽIVOTOPISU:
Jméno kandidáta.
"""

        prompts = build_cv_analysis_prompts(
            full_prompt,
            "Životopis kandidáta",
        )

        self.assertEqual(len(prompts), 3)
        self.assertIn("## 1. Sekce 1", prompts[0])
        self.assertIn("## 3. Sekce 3", prompts[0])
        self.assertNotIn("## 4. Sekce 4", prompts[0])
        self.assertIn("## 4. Sekce 4", prompts[1])
        self.assertIn("## 6. Sekce 6", prompts[1])
        self.assertIn("## 7. Sekce 7", prompts[2])
        self.assertIn("## 9. Sekce 9", prompts[2])
        self.assertTrue(all("Životopis kandidáta" in p for p in prompts))

    def test_analysis_parts_run_in_parallel_and_keep_their_order(self):
        active_calls = 0
        peak_active_calls = 0
        lock = threading.Lock()
        calls: list[tuple[str, str, dict[str, object], int]] = []

        def fake_analysis_part(
            part_name: str,
            prompt: str,
            response_schema: dict[str, object],
            max_output_tokens: int,
        ):
            nonlocal active_calls, peak_active_calls
            with lock:
                active_calls += 1
                peak_active_calls = max(peak_active_calls, active_calls)
                calls.append(
                    (part_name, prompt, response_schema, max_output_tokens)
                )

            try:
                time.sleep(0.05)
                response: dict[str, object] = {
                    "analysis_part": f"část {part_name}"
                }
                if part_name == "1":
                    response["profile"] = {"main_professions": ["Test"]}
                return json.dumps(response)
            finally:
                with lock:
                    active_calls -= 1

        with patch(
            "backend.routers.cv.run_cv_analysis_part",
            side_effect=fake_analysis_part,
        ):
            analysis, profile = asyncio.run(
                generate_cv_analysis_parts(("prompt 1", "prompt 2", "prompt 3"))
            )

        self.assertEqual(peak_active_calls, 2)
        calls_by_part = {call[0]: call for call in calls}
        self.assertEqual(calls_by_part["1"][1], "prompt 1")
        self.assertEqual(calls_by_part["2"][1], "prompt 2")
        self.assertEqual(calls_by_part["3"][1], "prompt 3")
        self.assertEqual(
            [calls_by_part[str(number)][3] for number in (1, 2, 3)],
            [8192, 4096, 8192],
        )
        self.assertEqual(
            analysis,
            "část 1\n\nčást 2\n\nčást 3",
        )
        self.assertEqual(profile, {"main_professions": ["Test"]})

    def test_invalid_part_response_fails_explicitly(self):
        with patch(
            "backend.routers.cv.run_cv_analysis_part",
            side_effect=[
                '{"analysis_part":"část 1","profile":{}}',
                "not json",
                '{"analysis_part":"část 3"}',
            ],
        ):
            with self.assertRaisesRegex(
                ValueError,
                "části 2 neobsahuje platný JSON",
            ):
                asyncio.run(
                    generate_cv_analysis_parts(
                        ("prompt 1", "prompt 2", "prompt 3")
                    )
                )

    def test_unavailable_primary_model_uses_valid_fallback(self):
        class FakeResponse:
            candidates = [type("Candidate", (), {"finish_reason": "STOP"})()]
            usage_metadata = None
            text = "response from fallback"

        with patch(
            "backend.services.ai_service.client.models.generate_content",
            side_effect=[
                RuntimeError("404 NOT_FOUND: model unavailable"),
                FakeResponse(),
            ],
        ) as generate_content:
            response = ask_ai("prompt")

        self.assertEqual(response, "response from fallback")
        self.assertEqual(
            [
                call.kwargs["model"]
                for call in generate_content.call_args_list
            ],
            list(GEMINI_MODELS),
        )
