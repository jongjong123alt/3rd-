"""Deadlines written without a year ("11/30(월) 22:00")."""
import json
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from services.due_date import resolve_due_text
from services.gemini_service import _normalize, analyze_notice

TODAY = date(2026, 11, 29)  # Sunday


class ResolveDueTextTests(unittest.TestCase):
    def test_course_notice_example(self):
        self.assertEqual(resolve_due_text("11/30(월) 22:00", TODAY)[0], "2026-11-30")

    def test_korean_month_day_and_weekday_word(self):
        self.assertEqual(resolve_due_text("12월 4일 금요일까지", TODAY)[0], "2026-12-04")

    def test_full_date_is_used_without_note(self):
        self.assertEqual(resolve_due_text("2027.01.08 23:59", TODAY), ("2027-01-08", ""))

    def test_date_long_past_this_year_moves_to_next_year(self):
        self.assertEqual(resolve_due_text("1/5", TODAY)[0], "2027-01-05")

    def test_recently_past_date_stays_in_this_year(self):
        self.assertEqual(resolve_due_text("11/20", TODAY)[0], "2026-11-20")

    def test_weekday_picks_matching_year(self):
        # 1/4 is Monday in 2027 (Sunday in 2026).
        self.assertEqual(resolve_due_text("1/4(월)", date(2026, 12, 20))[0], "2027-01-04")

    def test_unmatchable_weekday_stays_blank(self):
        # 11/30 is Monday in 2026 and Tuesday in 2027, never Sunday.
        self.assertEqual(resolve_due_text("11/30(일)", TODAY), ("", ""))

    def test_ambiguous_or_relative_text_stays_blank(self):
        for text in ("다음 주 금요일", "11/30 또는 12/7", "", "월요일 수업 전", "13/45"):
            with self.subTest(text=text):
                self.assertEqual(resolve_due_text(text, TODAY), ("", ""))

    def test_invalid_calendar_day_stays_blank(self):
        self.assertEqual(resolve_due_text("2/30", TODAY), ("", ""))


class NormalizeTests(unittest.TestCase):
    def base(self, **kw):
        data = dict(title="3회차 제출", course="소프트웨어개발", due_date="", summary="요약",
                    deliverables=["GitHub 링크"], tasks=["제출"])
        data.update(kw)
        return data

    def test_due_text_fills_due_date_with_note(self):
        result = _normalize(self.base(due_text="11/30(월) 22:00"), today=TODAY)
        self.assertEqual(result["due_date"], "2026-11-30")
        self.assertIn("2026년으로 계산", result["due_note"])

    def test_explicit_due_date_wins(self):
        result = _normalize(self.base(due_date="2026-12-01", due_text="11/30(월)"), today=TODAY)
        self.assertEqual(result["due_date"], "2026-12-01")
        self.assertNotIn("due_note", result)

    def test_prompt_asks_for_due_text_and_flow_end_to_end(self):
        payload = self.base(due_text="11/30 22:00")
        sdk = MagicMock()
        sdk.__enter__.return_value.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps(payload, ensure_ascii=False), candidates=[])
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}), \
                patch("services.gemini_service.genai.Client", return_value=sdk):
            result = analyze_notice("11/30(월) 22:00까지 제출하세요.")
        call = sdk.__enter__.return_value.models.generate_content.call_args.kwargs
        self.assertIn("due_text", call["contents"])
        self.assertIn("due_text", call["config"].response_json_schema["properties"])
        self.assertRegex(result["due_date"], r"^\d{4}-11-30$")
        self.assertIn("due_note", result)


if __name__ == "__main__":
    unittest.main()
