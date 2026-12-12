#!/usr/bin/env python3
"""Capture or import, locally redact, rescan, and privately archive one screenshot."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from typing import Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from PIL import Image

import archive
import redact_media


SCANNER = SCRIPT_DIR / "scan_macos.swift"
DEFAULT_STAGING_ROOT = archive.worktree_store.global_home() / "spotlight-staging"
REVIEW_REQUIRED = 3
CLEANUP_REQUIRED = 4


def write_private_json(path: Path, value: object) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(path, flags, 0o600), "w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")


def run_scanner(image: Path) -> dict:
    if sys.platform != "darwin" or not shutil.which("swift"):
        return {"regions": [], "warnings": ["local_macos_vision_unavailable"]}
    result = subprocess.run(
        ["swift", str(SCANNER), str(image)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return {"regions": [], "warnings": ["local_ocr_failed"]}
    try:
        scan = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"regions": [], "warnings": ["local_ocr_output_invalid"]}
    return scan


def capture_screen(output: Path) -> None:
    command = shutil.which("screencapture") or "/usr/sbin/screencapture"
    if sys.platform != "darwin" or not Path(command).is_file():
        raise ValueError("local screen capture is unavailable")
    subprocess.run([command, "-x", "-t", "png", str(output)], check=True)
    if not output.is_file():
        raise ValueError("local screen capture produced no image")


def scan_warnings(scan: dict, width: int, height: int) -> list[str]:
    if not isinstance(scan, dict) or not isinstance(scan.get("regions"), list):
        return ["local_ocr_output_invalid"]
    warnings = scan.get("warnings")
    if not isinstance(warnings, list) or any(not isinstance(item, str) for item in warnings):
        return ["local_ocr_output_invalid"]
    if warnings:
        return warnings
    size = (scan.get("width"), scan.get("height"))
    if any(type(n) is not int for n in size) or size != (width, height):
        return ["scan_dimensions_mismatch"]
    return []


def review_result(packet: Path | None, reasons: list[str]) -> dict:
    return {
        "status": "review_required",
        "visual_review": "required",
        "reason_codes": sorted(set(reasons)),
        "review_packet": str(packet) if packet else "",
    }


def prepare_capture(args: argparse.Namespace, packet: Path) -> Path:
    target = packet / "capture.png"
    if args.capture_screen:
        capture_screen(target)
        target.chmod(0o600)
        return target
    if not getattr(args, "consume_input", False):
        raise ValueError("--input requires --consume-input so no unmanaged raw copy remains")
    provided = args.input.expanduser()
    if provided.is_symlink():
        raise ValueError("input screenshot must not be a symlink")
    source = provided.resolve(strict=True)
    if not source.is_file():
        raise ValueError("input must be a screenshot file")
    with Image.open(source) as image:
        image.verify()
    os.replace(source, target)
    target.chmod(0o600)
    return target


def archive_output(args: argparse.Namespace, output: Path, masked_regions: int) -> dict:
    note = args.note.strip()
    pipeline_note = f"local automatic privacy pipeline; masked_regions={masked_regions}"
    note = f"{note}; {pipeline_note}" if note else pipeline_note
    namespace = SimpleNamespace(
        input=output,
        root=args.root,
        project=args.project,
        task=args.task,
        step=args.step,
        environment=args.environment,
        captured_at=args.captured_at,
        outcome=args.outcome,
        url=args.url,
        note=note,
        repository=getattr(args, "repository", ""),
        branch=getattr(args, "branch", ""),
        commit_sha=getattr(args, "commit_sha", ""),
        page_title=getattr(args, "page_title", ""),
        viewport=getattr(args, "viewport", ""),
        capture_group_id=getattr(args, "capture_group_id", ""),
        state=getattr(args, "state", ""),
        sequence_index=getattr(args, "sequence_index", None),
        what_visible=getattr(args, "what_visible", ""),
        what_proves=getattr(args, "what_proves", ""),
        why_captured=getattr(args, "why_captured", ""),
        known_gaps=getattr(args, "known_gaps", ""),
        suggested_caption=getattr(args, "suggested_caption", ""),
        article_topic=getattr(args, "article_topic", []),
    )
    return archive.save(namespace)


def process(
    args: argparse.Namespace,
    scan: Callable[[Path], dict] = run_scanner,
    cleanup: Callable[[Path], None] = shutil.rmtree,
) -> dict:
    staging_root = args.staging_root.expanduser()
    try:
        archive.private_directory(staging_root)
        packet = Path(tempfile.mkdtemp(prefix="review-", dir=staging_root))
        packet.chmod(0o700)
    except (OSError, ValueError):
        return review_result(None, ["private_staging_unavailable"])
    try:
        capture = prepare_capture(args, packet)
        width, height, _ = redact_media.dimensions(capture, False)
        initial = scan(capture)
        write_private_json(packet / "initial-scan.json", initial)
        warnings = scan_warnings(initial, width, height)
        if warnings:
            return review_result(packet, warnings)

        regions = initial["regions"]
        validated = []
        redacted = packet / "redacted.png"
        if regions:
            manifest = {
                "width": initial.get("width"),
                "height": initial.get("height"),
                "regions": regions,
            }
            manifest_path = packet / "masks.json"
            write_private_json(manifest_path, manifest)
            validated = redact_media.load_regions(manifest_path, width, height, None, False)
        redact_media.redact_image(capture, redacted, validated)
        redacted.chmod(0o600)

        verification = scan(redacted)
        write_private_json(packet / "verification-scan.json", verification)
        verification_warnings = [f"verification_{item}" for item in scan_warnings(verification, width, height)]
        if verification_warnings:
            return review_result(packet, verification_warnings)
        if verification.get("regions"):
            return review_result(packet, ["sensitive_regions_remain"])

        try:
            record = archive_output(args, redacted, len(regions))
        except sqlite3.Error:
            return review_result(packet, ["archive_index_failed"])
        result = {
            "status": "archived",
            "visual_review": "not_required",
            "masked_regions": len(regions),
            "record": record,
        }
        try:
            cleanup(packet)
        except OSError:
            result["status"] = "cleanup_required"
            result["warnings"] = ["staging_cleanup_failed"]
            result["review_packet"] = str(packet)
            return result
        try:
            staging_root.rmdir()
        except OSError:
            pass
        return result
    except redact_media.UnsupportedTransparency:
        return review_result(packet, ["unsupported_transparency"])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        details = {"error_type": type(error).__name__}
        details_path = packet / "error.json"
        try:
            if not details_path.exists():
                write_private_json(details_path, details)
        except OSError:
            pass
        return review_result(packet, ["local_pipeline_failed"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="existing local screenshot")
    source.add_argument("--capture-screen", action="store_true", help="capture the foreground macOS display")
    parser.add_argument("--consume-input", action="store_true",
                        help="move --input into private staging so no unmanaged raw copy remains")
    parser.add_argument("--project", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--step", required=True)
    parser.add_argument("--environment", default="")
    parser.add_argument("--captured-at", default="")
    parser.add_argument("--outcome", choices=("before", "success", "failure", "pending"), required=True)
    parser.add_argument("--url", default="")
    parser.add_argument("--note", default="")
    parser.add_argument("--repository", default="")
    parser.add_argument("--branch", default="")
    parser.add_argument("--commit-sha", default="")
    parser.add_argument("--page-title", default="")
    parser.add_argument("--viewport", default="")
    parser.add_argument("--capture-group-id", default="")
    parser.add_argument("--state", choices=archive.CAPTURE_STATES, default="")
    parser.add_argument("--sequence-index", type=int)
    parser.add_argument("--what-visible", default="")
    parser.add_argument("--what-proves", default="")
    parser.add_argument("--why-captured", default="")
    parser.add_argument("--known-gaps", default="")
    parser.add_argument("--suggested-caption", default="")
    parser.add_argument("--article-topic", action="append", default=[])
    parser.add_argument("--root", type=Path, default=archive.DEFAULT_ROOT)
    parser.add_argument("--staging-root", type=Path, default=DEFAULT_STAGING_ROOT)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not all((args.project.strip(), args.task.strip(), args.step.strip())):
        raise SystemExit("project, task, and step must be nonempty")
    result = process(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return {"archived": 0, "review_required": REVIEW_REQUIRED,
            "cleanup_required": CLEANUP_REQUIRED}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
