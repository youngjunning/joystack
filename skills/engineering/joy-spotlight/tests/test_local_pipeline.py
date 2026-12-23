import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "local_pipeline.py"
SCANNER = Path(__file__).resolve().parents[1] / "scripts" / "scan_macos.swift"
spec = importlib.util.spec_from_file_location("local_pipeline", SCRIPT)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class LocalPipelineTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None)
        self.addCleanup(temporary.cleanup)
        self.stack = Path(temporary.name)
        environment = patch.dict(os.environ, {"JOYSTACK_HOME": str(self.stack)})
        environment.start()
        self.addCleanup(environment.stop)

    def run_real_scanner(self, image: Path):
        result = subprocess.run(
            ["swift", str(SCANNER), str(image)], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result, json.loads(result.stdout)

    def args(self, root: Path, source: Path) -> argparse.Namespace:
        return argparse.Namespace(
            input=source,
            capture_screen=False,
            consume_input=True,
            project="sample-app",
            task="checkout flow",
            step="visible result",
            environment="local",
            outcome="success",
            url="",
            note="",
            captured_at="2026-12-12",
            repository="owner/sample-app",
            branch="main",
            commit_sha="abc123",
            page_title="Checkout",
            viewport="1280x720",
            capture_group_id="checkout-flow",
            state="result",
            sequence_index=2,
            what_visible="The completed checkout screen",
            what_proves="The checkout result is visible",
            why_captured="Keep evidence for a checkout article",
            known_gaps="Payment processing was simulated",
            suggested_caption="The verified checkout result",
            article_topic=["checkout reliability"],
            root=root / "archive",
            staging_root=root / "staging",
        )

    def test_masks_rescans_and_archives_without_visual_review(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            image = Image.new("RGB", (80, 40), "white")
            for x in range(10, 30):
                for y in range(5, 17):
                    image.putpixel((x, y), (5, 10, 20))
            image.save(source)
            scans = iter([
                {"width": 80, "height": 40, "regions": [
                    {"x": 10, "y": 5, "width": 20, "height": 12, "mode": "solid"}
                ], "warnings": []},
                {"width": 80, "height": 40, "regions": [], "warnings": []},
            ])

            result = pipeline.process(self.args(root, source), scan=lambda _: next(scans))

            self.assertEqual(result["status"], "archived")
            self.assertFalse(source.exists())
            self.assertEqual(result["visual_review"], "not_required")
            self.assertEqual(result["masked_regions"], 1)
            archived = Path(result["record"]["image"])
            self.assertEqual(result["record"]["what_proves"], "The checkout result is visible")
            self.assertTrue((self.stack / "state/joystack.sqlite3").is_file())
            with Image.open(archived) as output:
                self.assertEqual(output.getpixel((10, 5)), (233, 237, 241))
                self.assertEqual(output.info, {})
            self.assertFalse((root / "staging").exists())

    def test_clean_capture_is_reencoded_before_archive(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            metadata = PngImagePlugin.PngInfo()
            metadata.add_text("private", "should not survive")
            Image.new("RGB", (32, 16), "white").save(
                source, pnginfo=metadata, icc_profile=b"synthetic-source-profile",
            )
            scan_results = iter([
                {"width": 32, "height": 16, "regions": [], "warnings": []},
                {"width": 32, "height": 16, "regions": [], "warnings": []},
            ])

            result = pipeline.process(self.args(root, source), scan=lambda _: next(scan_results))

            self.assertEqual(result["status"], "archived")
            with Image.open(result["record"]["image"]) as output:
                self.assertEqual(output.info, {})

    def test_wrong_dimensions_in_either_scan_require_review_even_with_no_regions(self):
        valid = {"width": 32, "height": 16, "regions": [], "warnings": []}
        wrong = dict(valid, width=16)
        for scans, reason in (([wrong], "scan_dimensions_mismatch"),
                              ([valid, wrong], "verification_scan_dimensions_mismatch")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
                root = Path(directory)
                source = root / "source.png"
                Image.new("RGB", (32, 16)).save(source)
                reports = iter(scans)
                result = pipeline.process(self.args(root, source), scan=lambda _: next(reports))
                self.assertEqual(result["status"], "review_required")
                self.assertEqual(result["reason_codes"], [reason])
                self.assertTrue((Path(result["review_packet"]) / "capture.png").is_file())
                self.assertFalse((root / "archive").exists())

    def test_non_eight_bit_color_key_png_requires_review(self):
        # Two-pixel PNGs with the first pixel designated transparent via tRNS.
        fixtures = {
            "2-bit gray": "iVBORw0KGgoAAAANSUhEUgAAAAIAAAABAgAAAACb+Tj3AAAAAnRSTlMAAQGU/a4AAAAKSURBVHicY0gAAABiAGGxmHnyAAAAAElFTkSuQmCC",
            "4-bit gray": "iVBORw0KGgoAAAANSUhEUgAAAAIAAAABBAAAAAAUuc1XAAAAAnRSTlMACHhIRQoAAAAKSURBVHicY2gGAACFAITUsXOhAAAAAElFTkSuQmCC",
            "16-bit RGB": "iVBORw0KGgoAAAANSUhEUgAAAAIAAAABEAIAAAAr0DSeAAAABnRSTlMSNFZ4mryJ5E7mAAAAEUlEQVR4nGMQMgmrmLWHAQwAFKkCa0qJZSUAAAAASUVORK5CYII=",
        }
        for label, encoded in fixtures.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
                root = Path(directory)
                source = root / "input.png"
                source.write_bytes(base64.b64decode(encoded))
                result = pipeline.process(self.args(root, source), scan=lambda _: {
                    "width": 2, "height": 1, "regions": [], "warnings": [],
                })
                self.assertEqual(result["reason_codes"], ["unsupported_transparency"])
                self.assertEqual(result["status"], "review_required")
                self.assertTrue((Path(result["review_packet"]) / "capture.png").is_file())
                self.assertFalse((root / "archive").exists())

    def test_invalid_archive_index_preserves_original_index_and_review_packet(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16)).save(source)
            args = self.args(root, source)
            args.root.mkdir()
            index = args.root / "spotlight.sqlite3"
            index.write_bytes(b"synthetic-invalid-index")
            result = pipeline.process(args, scan=lambda _: {
                "width": 32, "height": 16, "regions": [], "warnings": [],
            })
            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["reason_codes"], ["archive_index_failed"])
            self.assertTrue((Path(result["review_packet"]) / "redacted.png").is_file())
            self.assertEqual(index.read_bytes(), b"synthetic-invalid-index")
            self.assertFalse(list(args.root.rglob("*.json")))
            self.assertFalse(list(args.root.rglob("*.png")))

    def test_scanner_warning_keeps_private_review_packet_and_does_not_archive(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)

            result = pipeline.process(
                self.args(root, source),
                scan=lambda _: {"width": 32, "height": 16, "regions": [],
                                "warnings": ["ocr_incomplete"]},
            )

            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["reason_codes"], ["ocr_incomplete"])
            packet = Path(result["review_packet"])
            self.assertTrue((packet / "capture.png").is_file())
            self.assertEqual(os.stat(packet).st_mode & 0o777, 0o700)
            self.assertEqual(os.stat(packet / "capture.png").st_mode & 0o777, 0o600)
            self.assertFalse((root / "archive").exists())
            self.assertNotIn("recognized_text", json.dumps(result))

    def test_residual_sensitive_region_requires_review(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)
            scans = iter([
                {"width": 32, "height": 16, "regions": [
                    {"x": 1, "y": 1, "width": 8, "height": 8, "mode": "solid"}
                ], "warnings": []},
                {"width": 32, "height": 16, "regions": [
                    {"x": 20, "y": 1, "width": 8, "height": 8, "mode": "solid"}
                ], "warnings": []},
            ])

            result = pipeline.process(self.args(root, source), scan=lambda _: next(scans))

            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["reason_codes"], ["sensitive_regions_remain"])
            packet = Path(result["review_packet"])
            self.assertTrue((packet / "redacted.png").is_file())
            self.assertFalse((root / "archive").exists())

    def test_input_requires_explicit_consumption(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)
            args = self.args(root, source)
            args.consume_input = False

            result = pipeline.process(args, scan=lambda _: self.fail("scanner must not run"))

            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["reason_codes"], ["local_pipeline_failed"])
            self.assertTrue(source.is_file())
            self.assertFalse((root / "archive").exists())

    def test_symlink_staging_root_returns_review_required(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)
            target = root / "elsewhere"
            target.mkdir()
            (root / "staging").symlink_to(target, target_is_directory=True)

            result = pipeline.process(self.args(root, source), scan=lambda _: self.fail("scanner must not run"))

            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["reason_codes"], ["private_staging_unavailable"])
            self.assertEqual(result["review_packet"], "")
            self.assertTrue(source.is_file())

    def test_cleanup_failure_signals_a_committed_archive_with_private_files_remaining(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)
            scans = iter([
                {"width": 32, "height": 16, "regions": [], "warnings": []},
                {"width": 32, "height": 16, "regions": [], "warnings": []},
            ])

            def fail_cleanup(_):
                raise OSError("injected cleanup failure")

            result = pipeline.process(
                self.args(root, source), scan=lambda _: next(scans), cleanup=fail_cleanup,
            )

            self.assertEqual(result["status"], "cleanup_required")
            self.assertEqual(result["visual_review"], "not_required")
            self.assertEqual(result["warnings"], ["staging_cleanup_failed"])
            with patch.object(pipeline, "process", return_value=result), patch("builtins.print"), patch(
                    "sys.argv", ["pipeline", "--project", "demo", "--task", "test", "--step", "end",
                                 "--outcome", "success", "--capture-screen"]):
                self.assertEqual(pipeline.main(), 4)
            self.assertTrue(Path(result["record"]["image"]).is_file())
            self.assertTrue(Path(result["review_packet"]).is_dir())

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_cli_runs_local_vision_and_archives_clean_capture(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            source = root / "source.png"
            Image.new("RGB", (32, 16), "white").save(source)
            result = subprocess.run([
                sys.executable, str(SCRIPT), "--input", str(source),
                "--consume-input",
                "--project", "sample-app", "--task", "local scan",
                "--step", "clean result", "--environment", "test",
                "--outcome", "success", "--root", str(root / "archive"),
                "--staging-root", str(root / "staging"),
            ], capture_output=True, text=True)

            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "archived")
            self.assertTrue(Path(payload["record"]["image"]).is_file())

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_detects_secret_text_without_emitting_it(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            source = Path(directory) / "secret.png"
            image = Image.new("RGB", (900, 140), "white")
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 42)
            ImageDraw.Draw(image).text((20, 35), "Email: secret@example.com", fill="black", font=font)
            image.save(source)

            completed, payload = self.run_real_scanner(source)

            self.assertNotIn("secret@example.com", completed.stdout)
            self.assertNotIn("secret@example.com", completed.stderr)
            self.assertTrue(any(region.get("kind") == "sensitive_text" for region in payload["regions"]))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_keeps_public_demo_url_readable(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 38)
            for index, url in enumerate((
                "design.example.com/notes/field-guide",
                "design.example.com/notes/getting-started-with-extensions",
                "design.example.com/notes/how-to-get-started-with-chrome-extensions-and-bookmarks",
            )):
                with self.subTest(url=url):
                    source = Path(directory) / f"demo-url-{index}.png"
                    image = Image.new("RGB", (2300, 150), "white")
                    ImageDraw.Draw(image).text((20, 40), url, fill="black", font=font)
                    image.save(source)

                    _, payload = self.run_real_scanner(source)

                    self.assertEqual(payload["regions"], [], "public demo URL should remain visible")
                    self.assertEqual(payload["warnings"], [], "public demo URL should not require review")

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_masks_url_with_credential_parameters(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 38)
            for index, url in enumerate((
                "https://example.com/?access_token=a1",
                "https://example.com/#access_token=b2",
                "https://example.com/?session_id=c3",
                "https://example.com/?key=d4",
                "https://example.com/?client_key=e5",
            )):
                with self.subTest(url=url):
                    source = Path(directory) / f"credential-url-{index}.png"
                    image = Image.new("RGB", (1200, 150), "white")
                    ImageDraw.Draw(image).text((20, 40), url, fill="black", font=font)
                    image.save(source)

                    completed, payload = self.run_real_scanner(source)

                    self.assertNotIn(url, completed.stdout)
                    self.assertTrue(any(region.get("kind") == "sensitive_text" for region in payload["regions"]))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_masks_opaque_alphanumeric_key(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            source = Path(directory) / "opaque-key.png"
            image = Image.new("RGB", (1000, 150), "white")
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 38)
            ImageDraw.Draw(image).text((20, 40), "ABC123DEF456GHI789JKL0", fill="black", font=font)
            image.save(source)

            _, payload = self.run_real_scanner(source)

            self.assertTrue(any(region.get("kind") == "sensitive_text" for region in payload["regions"]))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_detects_generated_qr_code(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            root = Path(directory)
            generator = root / "make_qr.swift"
            source = root / "qr.png"
            generator.write_text(r'''
import AppKit
import CoreImage
import Foundation
let filter = CIFilter(name: "CIQRCodeGenerator")!
filter.setValue("private-payload".data(using: .utf8)!, forKey: "inputMessage")
let image = filter.outputImage!.transformed(by: CGAffineTransform(scaleX: 12, y: 12))
let rep = NSCIImageRep(ciImage: image)
let output = NSImage(size: rep.size)
output.addRepresentation(rep)
let bitmap = NSBitmapImageRep(data: output.tiffRepresentation!)!
let png = bitmap.representation(using: .png, properties: [:])!
try! png.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
''')
            subprocess.run(["swift", str(generator), str(source)], check=True,
                           capture_output=True, text=True)

            _, payload = self.run_real_scanner(source)

            self.assertTrue(any(region.get("kind") == "barcode" for region in payload["regions"]))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_masks_value_next_to_sensitive_label(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            source = Path(directory) / "label-value.png"
            image = Image.new("RGB", (900, 140), "white")
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 42)
            draw = ImageDraw.Draw(image)
            draw.text((20, 35), "Account", fill="black", font=font)
            draw.text((300, 35), "12345", fill="black", font=font)
            image.save(source)

            _, payload = self.run_real_scanner(source)

        self.assertEqual(len(payload["regions"]), 1)
        region = payload["regions"][0]
        self.assertEqual(region["kind"], "sensitive_label_value")
        self.assertGreater(region["x"], 250, "the label itself must stay readable")

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_preserves_ui_labels_and_masks_actual_field_values(self):
        root = self.stack
        source = root / "settings.png"
        image = Image.new("RGB", (1220, 680), "#121b29")
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 32)
        draw = ImageDraw.Draw(image)
        visible = [
            (30, 27, "Developer Control Room"), (30, 90, "运行总览"), (185, 90, "01"),
            (30, 150, "数据库查询"), (185, 150, "02"), (30, 210, "账号池"),
            (260, 90, "我的账号"), (880, 90, "新增账号"), (880, 150, "导入 Cookie"),
            (260, 160, "账号示例 · ••••27"), (260, 227, "Cookie"),
            (650, 227, "刷新列表"), (260, 291, "邮箱："), (260, 356, "工号"),
            (260, 420, "密码："), (260, 484, "姓名："),
        ]
        sensitive = [
            (370, 291, "alice@example.com"), (380, 356, "12345678"),
            (370, 420, "synth*Password9"), (370, 484, "林小雨"),
            (260, 548, "https://example.com/?token=demo42value"),
        ]
        for x, y, text in visible + sensitive:
            draw.text((x, y), text, fill="#f4f8ff", font=font)
        image.save(source)

        result = pipeline.process(self.args(root, source))
        self.assertEqual(result["status"], "archived", result.get("reason_codes"))
        with Image.open(result["record"]["image"]) as redacted:
            for x, y, label in visible:
                box = draw.textbbox((x, y), label, font=font)
                self.assertEqual(redacted.crop(box).tobytes(), image.crop(box).tobytes(), label)
            url_prefix = draw.textbbox((260, 548), "https://example.com", font=font)
            self.assertEqual(redacted.crop(url_prefix).tobytes(), image.crop(url_prefix).tobytes())
            token_start = 260 + int(draw.textlength("https://example.com/?token=", font=font))
            for x, y, text in sensitive[:-1] + [(token_start, 548, "demo42value")]:
                crop = redacted.crop(draw.textbbox((x, y), text, font=font))
                colors = {color for _, color in crop.getcolors(crop.width * crop.height)}
                self.assertIn((233, 237, 241), colors, text)
                self.assertNotIn((244, 248, 255), colors, text)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_preserves_corroborated_documentation_titles(self):
        source = self.stack / "product-docs.png"
        image = Image.new("RGB", (980, 700), "#121b29")
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 32)
        draw = ImageDraw.Draw(image)
        clipped = "Sample Sandbox 使用文存"  # Simulate OCR's last-character substitution at the right edge.
        clipped_x = image.width - int(draw.textlength(clipped, font=font)) - 2
        visible = [
            (30, 25, "Sample Sandbox"),
            (30, 100, "Sample Sandbox 使用文档"),
            (clipped_x, 160, clipped),
            (30, 220, "镜像与快速模板"),
        ]
        sensitive = [
            (30, 290, "Michael Smith"),
            (30, 365, "alice@example.com"),
            (30, 440, "Token: synth42tokenvalue"),
            (30, 510, "Michael Smith 使用文档"),
            (30, 585, "Token: Sample Sandbox"),
        ]
        for x, y, text in visible + sensitive:
            draw.text((x, y), text, fill="#f4f8ff", font=font)
        image.save(source)

        result = pipeline.process(self.args(self.stack, source))
        self.assertEqual(result["status"], "archived", result.get("reason_codes"))
        with Image.open(result["record"]["image"]) as output:
            for x, y, text in visible:
                box = draw.textbbox((x, y), text, font=font)
                self.assertEqual(output.crop(box).tobytes(), image.crop(box).tobytes(), text)
            for x, y, text in sensitive:
                prefix = "Token: " if text.startswith("Token: ") else ""
                box = draw.textbbox((x + int(draw.textlength(prefix, font=font)), y),
                                    text.removeprefix(prefix), font=font)
                crop = output.crop(box)
                colors = {color for _, color in crop.getcolors(crop.width * crop.height)}
                self.assertIn((233, 237, 241), colors, text)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "macOS Vision unavailable")
    def test_real_scanner_warns_on_unclassified_long_text(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("JOYSTACK_WORKSPACE") or None) as directory:
            source = Path(directory) / "long-text.png"
            image = Image.new("RGB", (2400, 120), "white")
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 28)
            text = ("This ordinary paragraph contains enough unclassified words that local privacy "
                    "rules must request review instead of silently archiving the screenshot.")
            ImageDraw.Draw(image).text((20, 30), text, fill="black", font=font)
            image.save(source)

            completed, payload = self.run_real_scanner(source)

            self.assertNotIn(text, completed.stdout)
            self.assertIn("unclassified_text_block", payload["warnings"])
            self.assertGreaterEqual(payload["max_text_length"], 64)

    def test_face_detection_request_remains_wired_into_scanner(self):
        source = SCANNER.read_text()
        self.assertIn("VNDetectFaceRectanglesRequest", source)
        self.assertIn("perform([request, faceRequest, barcodeRequest])", source)
        self.assertIn("for observation in faceRequest.results", source)
        self.assertIn('kind: "face"', source)


if __name__ == "__main__":
    unittest.main()
