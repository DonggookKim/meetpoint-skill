import argparse
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from zipfile import ZipFile

from build import PNG_MAGIC, build, https_url


def png(size=256):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    return (PNG_MAGIC
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes((size + 1) * size)))
            + chunk(b"IEND", b""))


class SubmissionPackageTest(unittest.TestCase):
    def test_build_and_inspect_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            icon = work / "fixture.png"
            icon.write_bytes(png())
            output = work / "test-only.zip"
            # For format validation only. These are not real published listing URLs.
            base = "https://meetpoint-skill-gytg.vercel.app/"
            build(argparse.Namespace(
                version="0.2.0", publisher="Test Publisher", website=base + "about",
                support=base + "support", privacy=base + "privacy",
                terms=base + "terms", demo=base + "demo", icon=icon,
                output=output, country=["KR"],
            ))
            with ZipFile(output) as package:
                self.assertIsNone(package.testzip())
                self.assertEqual(set(package.namelist()),
                                 {"plugin.json", "mcp.json", "assets/icon.png"})
                manifest = json.loads(package.read("plugin.json"))
                meta = manifest["extensions"]["com.openai"]
                self.assertNotIn("apps", manifest)
                self.assertNotIn("apps", meta)
                self.assertEqual(meta["interface"]["category"], "Travel")
                self.assertEqual(meta["publication"]["countries"], ["KR"])
                self.assertLessEqual(len(meta["interface"]["shortDescription"]), 30)
                review = meta["review"]
                self.assertEqual(len(review["test_cases"]["positive"]), 5)
                self.assertEqual(len(review["test_cases"]["negative"]), 3)
                for case in review["test_cases"]["positive"]:
                    self.assertEqual(case["tools_triggered"], "recommend")
                    self.assertTrue(case["prompt"] and case["expected_behavior"])
                mcp = json.loads(package.read("mcp.json"))
                server = mcp["mcpServers"]["meetpoint-vercel"]
                self.assertEqual(set(server), {"url", "type"})
                self.assertEqual(server["url"], base + "mcp")

    def test_rejects_placeholder_and_credentials(self):
        for url in ("", "http://openai.com", "https://example.com/demo",
                    "https://user:secret@openai.com/demo"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    https_url(url)

    def test_rejects_small_or_damaged_icon(self):
        from build import checked_icon
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / "fixture.png"
            for data in (png(64), png()[:-1], b"not PNG"):
                icon.write_bytes(data)
                with self.assertRaises(ValueError):
                    checked_icon(icon)


if __name__ == "__main__":
    unittest.main()
