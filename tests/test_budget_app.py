import contextlib
import io
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.models import Filters
from budget_app.services import BudgetService
from budget_app.storage import read_jsonl_reversed, write_atomic


class CliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def run_cli(self, *args, answers=()):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", side_effect=[*answers, EOFError]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([*args, "--data-dir", str(self.folder)])
            except SystemExit as stop:
                code = stop.code
        self.assertNotIn("Traceback", err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def add(self, date, kind, category, amount, memo="", tags=""):
        code, out, _ = self.run_cli("add", answers=[date, kind, category, str(amount), memo, tags])
        self.assertEqual(code, 0)
        return out.strip().split("id=")[1]

    def test_add_reasks_until_valid(self):
        code, out, _ = self.run_cli("add", answers=[
            "2024-13-40", "2024-01-15", "gift", "expense", "nope", "food", "-5", "0", "15000", "점심", "meal, meal"])
        self.assertEqual(code, 0)
        self.assertEqual(out.count("[오류]"), 5)
        self.assertIn("id=TX-000001", out)

    def test_newest_first_even_if_added_out_of_order(self):
        for day in ("2024-01-10", "2024-01-20", "2024-01-05", "2024-01-20"):
            self.add(day, "expense", "food", 100)
        _, out, _ = self.run_cli("list", "--limit", "3")
        self.assertEqual([line[:9] for line in out.splitlines()[2:]], ["TX-000004", "TX-000002", "TX-000001"])

    def test_update_moves_and_delete_never_reuses_id(self):
        first = self.add("2024-01-10", "expense", "food", 100, "커피", "a")
        second = self.add("2024-01-11", "expense", "food", 200)
        self.assertEqual(self.run_cli("update", "--id", first, "--date", "2024-02-01", "--amount", "300")[0], 0)
        tx = next(BudgetService(self.folder).search(Filters()))
        self.assertEqual((tx.id, tx.amount, tx.memo, tx.tags), (first, 300, "커피", ["a"]))
        self.assertEqual(self.run_cli("delete", "--id", second)[0], 0)
        self.assertEqual(self.add("2024-01-01", "income", "salary", 1), "TX-000003")
        for args in (("delete", "--id", "TX-999999"), ("update", "--id", "TX-999999", "--memo", "x"), ("update", "--id", first)):
            code, _, err = self.run_cli(*args)
            self.assertEqual(code, 1)
            self.assertIn("[힌트]", err)

    def test_search_filters(self):
        self.add("2024-01-10", "expense", "food", 100, "Lunch", "meal")
        self.add("2024-02-10", "income", "salary", 200, "pay")
        for args, count in ((("--q", "LUN"), 1), (("--tag", "meal"), 1), (("--type", "income"), 1),
                            (("--from", "2024-01-11"), 1), (("--to", "2024-01-10", "--category", "food"), 1)):
            self.assertEqual(self.run_cli("search", *args)[1].count("TX-"), count, args)
        self.assertEqual(self.run_cli("search", "--from", "2024-02-01", "--to", "2024-01-01")[0], 1)

    def test_summary_and_budget(self):
        self.assertIn("데이터 없음", self.run_cli("summary", "--month", "2024-01")[1])
        self.add("2024-01-31", "income", "salary", 1000)
        self.add("2024-01-01", "expense", "food", 300)
        self.add("2024-01-02", "expense", "rent", 400)
        self.add("2024-02-01", "expense", "rent", 999)
        self.run_cli("budget", "set", "--month", "2024-01", "--amount", "500")
        out = self.run_cli("summary", "--month", "2024-01", "--top", "1")[1]
        for text in ("총 지출: 700원", "잔액: 300원", "140.0%", "[경고] 예산을 200원 초과", "1) rent 400원"):
            self.assertIn(text, out)
        self.assertNotIn("2) ", out)

    def test_category_in_use_cannot_be_removed(self):
        self.run_cli("category", "add", answers=["pet"])
        self.add("2024-01-01", "expense", "pet", 1)
        self.assertEqual(self.run_cli("category", "remove", "pet")[0], 1)
        self.assertEqual(self.run_cli("category", "remove", "etc")[0], 0)
        self.assertNotIn("etc", self.run_cli("category", "list")[1])

    def test_import_export_round_trip(self):
        sample = Path(__file__).parent.parent / "examples/import.csv"
        code, out, _ = self.run_cli("import", "--from", str(sample))
        self.assertEqual(code, 0)
        self.assertIn("imported=4, skipped=1", out)
        target = self.folder / "out.csv"
        self.assertEqual(self.run_cli("export", "--out", str(target))[0], 1)
        self.assertIn("(4 records)", self.run_cli("export", "--out", str(target), "--month", "2024-01")[1])
        self.assertIn("imported=4, skipped=0", self.run_cli("import", "--from", str(target))[1])
        self.assertEqual(self.run_cli("import", "--from", "없는파일.csv")[0], 1)

    def test_recurring_is_idempotent_and_uses_last_day(self):
        self.run_cli("recurring", "add", "--day", "31", "--type", "expense", "--category", "rent", "--amount", "5")
        self.assertIn("1건", self.run_cli("recurring", "apply", "--month", "2024-02")[1])
        self.assertIn("0건", self.run_cli("recurring", "apply", "--month", "2024-02")[1])
        self.assertIn("2024-02-29", self.run_cli("list")[1])

    def test_backup_and_bad_options(self):
        self.add("2024-01-01", "expense", "food", 1)
        self.assertEqual(self.run_cli("backup")[0], 0)
        self.assertTrue(list(self.folder.glob("backups/*/transactions.jsonl")))
        for args in (("list", "--limit", "0"), ("nope",), ("summary",)):
            self.assertEqual(self.run_cli(*args)[0], 2)

    def test_corrupted_file_and_interrupt(self):
        self.add("2024-01-01", "expense", "food", 1)
        self.assertEqual(self.run_cli("add", answers=["2024-01-01"])[0], 130)
        (self.folder / "transactions.jsonl").write_text("{깨짐\n", encoding="utf-8")
        self.assertIn("손상", self.run_cli("list")[2])


class StorageTest(unittest.TestCase):
    def test_reverse_reader_at_every_chunk_size(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "a.jsonl"
            rows = [{"n": i, "memo": "한글메모" * (i % 4)} for i in range(20)]
            write_atomic(path, rows)
            for size in (1, 2, 3, 7, 64, 10000):
                self.assertEqual(list(read_jsonl_reversed(path, size)), rows[::-1])

    def test_failed_write_keeps_original(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "a.jsonl"
            write_atomic(path, [{"ok": 1}])

            def broken():
                yield {"ok": 2}
                raise RuntimeError

            with self.assertRaises(RuntimeError):
                write_atomic(path, broken())
            self.assertEqual(path.read_text(), '{"ok": 1}\n')
            self.assertEqual(len(list(Path(temp).iterdir())), 1)

    def test_latest_rows_do_not_load_whole_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "a.jsonl"
            write_atomic(path, ({"n": i, "memo": "x" * 100} for i in range(50_000)))
            tracemalloc.start()
            self.assertEqual(next(read_jsonl_reversed(path))["n"], 49_999)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            self.assertLess(peak, path.stat().st_size / 20)


if __name__ == "__main__":
    unittest.main()
