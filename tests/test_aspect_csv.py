import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "aspect_csv.py"
ORDER = "보습 기능 밀착 가격 향 편의성 기타 외형 포장 품질 피부".split()


class CsvTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "in.csv"
        self.out = self.root / "out.csv"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), str(self.source), *args],
                              cwd=self.root, capture_output=True, text=True)

    def test_group_and_export(self):
        review = '한글, "예문"\n다음 줄'
        with self.source.open("w", newline="", encoding="utf-8-sig") as handle:
            csv.writer(handle).writerows([["aspect", "text", "label"], ["향", review, 1],
                ["가격", review, 0], ["향", review, 0], ["피부", "가", 1]])
        before = self.source.read_bytes()
        check = self.cli()
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("중복 1행", check.stdout)
        self.assertEqual(list(self.root.iterdir()), [self.source])
        result = self.cli("--output", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.out.open(encoding="utf-8-sig", newline="") as handle:
            header, first, second = list(csv.reader(handle))
        self.assertEqual(header, ["text", *ORDER])
        self.assertEqual(first, ["가", *(["0"] * 10), "1"])
        self.assertEqual(second, [review, *["1" if a in ("가격", "향") else "0" for a in ORDER]])
        self.assertEqual(before, self.source.read_bytes())

    def test_invalid_data_aborts_whole_export(self):
        for row in ["다음,미등록,1", " ,향,0", "다음,향,", "다음,향,2", "다음,향", '"닫히지 않음']:
            with self.subTest(row=row):
                self.source.write_text("text,aspect,label\n유효,향,1\n" + row, encoding="utf-8")
                result = self.cli("--output", self.out)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("오류", result.stderr)
                self.assertFalse(self.out.exists())

    def test_missing_file_header_data_and_bad_encoding(self):
        for content in [None, b"", b"text,label\n", b"text,aspect,label,label\n",
                        b"text,aspect,label\n", b"\xff"]:
            with self.subTest(content=content):
                if content is not None:
                    self.source.write_bytes(content)
                self.assertNotEqual(self.cli("--output", self.out).returncode, 0)
                self.assertFalse(self.out.exists())

    def test_collision_and_symlinks(self):
        self.source.write_text("text,aspect,label\n합성,향,0\n", encoding="utf-8")
        original = self.source.read_bytes()
        self.out.write_bytes(b"keep")
        for path in (self.source, self.out):
            self.assertNotEqual(self.cli("--output", path).returncode, 0)
        self.assertEqual(self.out.read_bytes(), b"keep")
        for target in (self.source, self.root / "absent"):
            link = self.root / ("link-" + target.name)
            link.symlink_to(target)
            self.assertNotEqual(self.cli("--output", link).returncode, 0)
            self.assertTrue(link.is_symlink())
        self.assertFalse((self.root / "absent").exists())
        self.assertEqual(self.source.read_bytes(), original)
