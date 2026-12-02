#!/usr/bin/env python3
"""
sync_station_assets.py
-----------------------
Reusable asset sync/verify script for the McMurdo Station Map.
Fetches and compares all station map data (JSON catalog, interactive SVG map,
building photos, and PDF building info sheets) from https://www.mcmurdo.usap.gov/map/
against local offline assets, reporting exact content and SHA-256 hash changes.

Features:
- Always checks live mcm-map-data.json and reports added/removed/modified buildings.
- Extracts live <svg id="map-site"> from the station webpage and compares normalized
  content + element IDs against map_core.svg.
- Verifies all building photos and PDFs against live web content via SHA-256 hashes
  by default (or HTTP HEAD ETag/Last-Modified/Content-Length with --quick).
- Reports Added, Updated (with old -> new SHA-256), Removed/Orphaned, Unchanged, and Failed files.
- Supports --check (dry-run) mode to inspect upstream changes without modifying disk files.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://www.mcmurdo.usap.gov/map/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) McMurdoMap-Android/1.0"
DEFAULT_DELAY = 0.5  # seconds between requests
MAX_RETRIES = 3
MANIFEST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".sync_manifest.json")

IGNORED_SVG_GROUPS = {
    "BUILDINGS_AND_STRUCTURES",
    "STORAGE_TANKS",
    "CONSTRUCTION",
    "WATER_AND_SEA_ICE",
    "SHORELINE",
    "ROADS_AND_TRAILS",
    "MAP-SITE",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str | None:
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def request_url(url: str, method: str = "GET", delay: float = DEFAULT_DELAY):
    """Fetches a URL or its HEAD metadata with rate limiting and retries."""
    headers = {"User-Agent": USER_AGENT}
    req = urllib.request.Request(url, method=method, headers=headers)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if delay > 0:
                time.sleep(delay)
            with urllib.request.urlopen(req, timeout=20) as resp:
                resp_headers = {
                    "etag": resp.headers.get("ETag"),
                    "last_modified": resp.headers.get("Last-Modified"),
                    "content_length": int(resp.headers.get("Content-Length"))
                    if resp.headers.get("Content-Length") and resp.headers.get("Content-Length").isdigit()
                    else None,
                }
                body = b"" if method == "HEAD" else resp.read()
                return body, resp_headers
        except Exception as e:
            if attempt == MAX_RETRIES:
                return None, {"error": str(e)}
            time.sleep(max(0.2, delay) * (2 ** attempt))
    return None, {"error": "Unknown error"}


def atomic_write(dest_path: str, content: bytes):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    tmp_path = dest_path + ".tmp"
    with open(tmp_path, "wb") as f:
        f.write(content)
    if os.path.exists(dest_path):
        os.remove(dest_path)
    os.rename(tmp_path, dest_path)


def load_manifest() -> dict:
    if not os.path.exists(MANIFEST_PATH):
        return {}
    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_manifest(manifest: dict):
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)


def extract_svg_element_ids(svg_text: str) -> set[str]:
    raw_ids = set(re.findall(r'<[a-zA-Z]+\b[^>]*\bid=["\']([A-Za-z0-9_\-]+)["\']', svg_text))
    return {
        sid for sid in raw_ids
        if not sid.startswith("_") and sid.upper() not in IGNORED_SVG_GROUPS
    }


def normalize_svg_lines(svg_text: str) -> list[str]:
    return [line.strip() for line in svg_text.splitlines() if line.strip()]


def diff_building_catalog(local_list: list[dict], live_list: list[dict]) -> dict:
    local_map = {b.get("id"): b for b in local_list if b.get("id")}
    live_map = {b.get("id"): b for b in live_list if b.get("id")}

    added = sorted(set(live_map) - set(local_map))
    removed = sorted(set(local_map) - set(live_map))
    modified = []

    for bid in sorted(set(local_map) & set(live_map)):
        old_b = local_map[bid]
        new_b = live_map[bid]
        if old_b != new_b:
            all_keys = sorted(set(old_b.keys()) | set(new_b.keys()))
            changed_fields = [k for k in all_keys if old_b.get(k) != new_b.get(k)]
            modified.append((bid, new_b.get("name", ""), changed_fields))

    return {
        "added": [(bid, live_map[bid].get("name", "")) for bid in added],
        "removed": [(bid, local_map[bid].get("name", "")) for bid in removed],
        "modified": modified,
    }


def copy_core_extracted_assets(extracted_dir, target_dir):
    """Copies base CSS, JS, fonts, and UI images from extracted_web to target assets."""
    if not os.path.exists(extracted_dir):
        return
    print(f"[*] Copying core web framework assets from '{extracted_dir}' to '{target_dir}'...")
    for root, _, files in os.walk(extracted_dir):
        rel = os.path.relpath(root, extracted_dir)
        dest_root = os.path.join(target_dir, rel) if rel != "." else target_dir
        os.makedirs(dest_root, exist_ok=True)
        for f in files:
            if f == "index.html" or f.lower().endswith((".jpg", ".jpeg")):
                continue
            src_f = os.path.join(root, f)
            dest_f = os.path.join(dest_root, f)
            if not os.path.exists(dest_f):
                shutil.copy2(src_f, dest_f)
    print("  [OK] Core web framework assets synced.")


def sync_binary_collection(
    label: str,
    rel_keys: list[str],
    local_dir: str,
    url_prefix: str,
    manifest: dict,
    delay: float,
    quick: bool,
    force: bool,
    check_only: bool,
    allowed_exts: tuple[str, ...],
    excluded_names: set[str] | None = None,
) -> dict:
    """Checks/syncs photos or PDFs by SHA-256 hash (or HEAD ETag+size in --quick mode)."""
    excluded_names = excluded_names or set()
    added, updated, unchanged, failed = [], [], [], []
    downloaded_bytes = 0

    for i, name in enumerate(rel_keys, 1):
        target = os.path.join(local_dir, name)
        url = f"{BASE_URL}{url_prefix}{urllib.parse.quote(name)}"
        manifest_key = f"{url_prefix}{name}"
        local_hash = sha256_file(target)
        cached = manifest.get(manifest_key, {})

        # Fast path when --quick is passed: rely on HTTP HEAD metadata + local SHA-256 vs manifest
        if quick and not force and local_hash and cached.get("sha256") == local_hash:
            _, head_info = request_url(url, method="HEAD", delay=delay)
            if "error" not in head_info:
                same_etag = bool(cached.get("etag") and head_info.get("etag") == cached.get("etag"))
                same_len = head_info.get("content_length") == cached.get("content_length")
                same_mod = cached.get("last_modified") == head_info.get("last_modified")
                if (same_etag and same_len) or (same_mod and same_len):
                    unchanged.append(name)
                    continue

        # Full content/hash verification
        remote_bytes, resp_info = request_url(url, method="GET", delay=delay)
        if remote_bytes is None:
            print(f"  [{i}/{len(rel_keys)}] [FAIL] {name}: {resp_info.get('error')}")
            failed.append((name, resp_info.get("error", "fetch error")))
            continue

        remote_hash = sha256_bytes(remote_bytes)
        manifest[manifest_key] = {
            "sha256": remote_hash,
            "size": len(remote_bytes),
            "etag": resp_info.get("etag"),
            "last_modified": resp_info.get("last_modified"),
        }

        if local_hash is None:
            downloaded_bytes += len(remote_bytes)
            added.append((name, len(remote_bytes), remote_hash))
            action = "WOULD ADD" if check_only else "NEW"
            print(f"  [{i}/{len(rel_keys)}] [{action}] {name} ({len(remote_bytes)/1024:.1f} KB, sha256:{remote_hash[:12]})")
            if not check_only:
                atomic_write(target, remote_bytes)
        elif force or local_hash != remote_hash:
            if local_hash != remote_hash:
                downloaded_bytes += len(remote_bytes)
                updated.append((name, len(remote_bytes), local_hash, remote_hash))
                action = "WOULD UPDATE" if check_only else "UPDATED"
                print(
                    f"  [{i}/{len(rel_keys)}] [{action}] {name} "
                    f"(sha256 {local_hash[:12]} -> {remote_hash[:12]})"
                )
                if not check_only:
                    atomic_write(target, remote_bytes)
            else:
                unchanged.append(name)
        else:
            unchanged.append(name)

    # Identify local files no longer referenced by catalog
    orphaned = []
    if os.path.exists(local_dir):
        referenced = set(rel_keys)
        for fname in sorted(os.listdir(local_dir)):
            if fname in excluded_names:
                continue
            if fname.lower().endswith(allowed_exts) and fname not in referenced:
                orphaned.append(fname)

    return {
        "label": label,
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "orphaned": orphaned,
        "failed": failed,
        "downloaded_bytes": downloaded_bytes,
    }


def sync_assets(
    target_dir: str,
    delay: float = DEFAULT_DELAY,
    skip_photos: bool = False,
    skip_docs: bool = False,
    quick: bool = False,
    force: bool = False,
    check_only: bool = False,
):
    start_time = time.time()
    mode_label = "DRY-RUN CHECK (no files modified)" if check_only else ("QUICK HEAD+HASH" if quick else "FULL SHA-256 VERIFY")

    print("=" * 74)
    print(" McMurdo Station Map — Asset Verifier & Synchronizer")
    print("=" * 74)
    print(f"Target Directory : {os.path.abspath(target_dir)}")
    print(f"Mode             : {mode_label}")
    print(f"Rate-limit delay : {delay:.2f}s per request")
    print(f"Options          : skip_photos={skip_photos}, skip_docs={skip_docs}, force={force}")
    print("-" * 74)

    json_dir = os.path.join(target_dir, "assets", "json")
    img_dir = os.path.join(target_dir, "assets", "img")
    photos_dir = os.path.join(img_dir, "buildings")
    doc_dir = os.path.join(target_dir, "assets", "documents")

    if not check_only:
        os.makedirs(target_dir, exist_ok=True)
        os.makedirs(json_dir, exist_ok=True)
        os.makedirs(img_dir, exist_ok=True)
        os.makedirs(photos_dir, exist_ok=True)
        os.makedirs(doc_dir, exist_ok=True)
        copy_core_extracted_assets("extracted_web", target_dir)

    manifest = load_manifest()
    any_asset_changed = False

    # 1. Live JSON catalog check & semantic comparison
    json_path = os.path.join(json_dir, "mcm-map-data.json")
    json_url = f"{BASE_URL}assets/json/mcm-map-data.json"
    print(f"\n[1/4] Checking station catalog metadata ({json_url})...")

    local_buildings = []
    local_json_bytes = None
    if os.path.exists(json_path):
        with open(json_path, "rb") as f:
            local_json_bytes = f.read()
        try:
            local_buildings = json.loads(local_json_bytes.decode("utf-8", errors="ignore"))
        except Exception:
            local_buildings = []

    live_json_bytes, json_resp = request_url(json_url, method="GET", delay=delay)
    json_diff = {"added": [], "removed": [], "modified": []}
    json_changed = False

    if live_json_bytes:
        live_buildings = json.loads(live_json_bytes.decode("utf-8", errors="ignore"))
        json_diff = diff_building_catalog(local_buildings, live_buildings)
        json_changed = bool(json_diff["added"] or json_diff["removed"] or json_diff["modified"]) or (local_json_bytes is None)

        live_json_hash = sha256_bytes(live_json_bytes)
        manifest["assets/json/mcm-map-data.json"] = {
            "sha256": live_json_hash,
            "size": len(live_json_bytes),
            "etag": json_resp.get("etag"),
            "last_modified": json_resp.get("last_modified"),
        }

        if json_changed or force:
            any_asset_changed = any_asset_changed or json_changed
            print(
                f"  [CHANGED] Catalog differs from local "
                f"(+{len(json_diff['added'])} added, -{len(json_diff['removed'])} removed, ~{len(json_diff['modified'])} modified)"
            )
            for bid, name in json_diff["added"]:
                print(f"    + {bid}: {name}")
            for bid, name in json_diff["removed"]:
                print(f"    - {bid}: {name}")
            for bid, name, fields in json_diff["modified"]:
                print(f"    ~ {bid} ({name}): {', '.join(fields)}")
            if not check_only:
                atomic_write(json_path, live_json_bytes)
        else:
            print(f"  [UNCHANGED] Catalog matches live server semantically ({len(live_buildings)} entries, sha256:{live_json_hash[:12]}).")
        buildings = live_buildings
    elif local_buildings:
        print(f"  [WARN] Could not reach server ({json_resp.get('error')}); using cached local catalog.")
        buildings = local_buildings
    else:
        print("  [FATAL] No catalog available locally and cannot reach server.")
        return False

    # 2. Live SVG map check & ID comparison
    svg_path = os.path.join(target_dir, "map_core.svg")
    print(f"\n[2/4] Checking station SVG vector map ({BASE_URL})...")
    live_html_bytes, html_resp = request_url(BASE_URL, method="GET", delay=delay)
    svg_changed = False
    svg_added_ids, svg_removed_ids = set(), set()

    if live_html_bytes:
        live_html = live_html_bytes.decode("utf-8", errors="ignore")
        match = re.search(r'<svg\b[^>]*id=["\']map-site["\'][^>]*>.*?</svg>', live_html, re.S)
        if match:
            live_svg = match.group(0).strip()
            local_svg = open(svg_path, "r", encoding="utf-8").read().strip() if os.path.exists(svg_path) else ""
            svg_changed = normalize_svg_lines(live_svg) != normalize_svg_lines(local_svg)

            live_svg_ids = extract_svg_element_ids(live_svg)
            local_svg_ids = extract_svg_element_ids(local_svg) if local_svg else set()
            svg_added_ids = live_svg_ids - local_svg_ids
            svg_removed_ids = local_svg_ids - live_svg_ids

            live_svg_hash = sha256_bytes(("\n".join(normalize_svg_lines(live_svg))).encode("utf-8"))
            manifest["map_core.svg"] = {
                "sha256": live_svg_hash,
                "size": len(live_svg.encode("utf-8")),
                "etag": html_resp.get("etag"),
                "last_modified": html_resp.get("last_modified"),
            }

            if svg_changed or force:
                any_asset_changed = any_asset_changed or svg_changed
                print(
                    f"  [CHANGED] map_core.svg differs from live webpage "
                    f"(+{len(svg_added_ids)} IDs, -{len(svg_removed_ids)} IDs, normalized sha256:{live_svg_hash[:12]})"
                )
                for sid in sorted(svg_added_ids):
                    print(f"    + SVG ID added: {sid}")
                for sid in sorted(svg_removed_ids):
                    print(f"    - SVG ID removed: {sid}")
                if not check_only:
                    atomic_write(svg_path, (live_svg + "\n").encode("utf-8"))
            else:
                print(f"  [UNCHANGED] map_core.svg matches live webpage ({len(live_svg_ids)} mapped IDs, normalized sha256:{live_svg_hash[:12]}).")
        else:
            print("  [WARN] Could not locate <svg id=\"map-site\"> on live webpage.")
    else:
        print(f"  [WARN] Could not fetch live webpage ({html_resp.get('error')}); skipping SVG check.")

    # Collect unique photos and info sheets
    photos = sorted({b.get("photo") for b in buildings if b.get("photo") and b.get("photo") != "no-image.png"})
    info_sheets = sorted({b.get("info_sheet") for b in buildings if b.get("info_sheet")})

    # 3. Photos verification/sync
    photo_report = None
    if not skip_photos:
        print(f"\n[3/4] Verifying {len(photos)} building photos against live server...")
        photo_report = sync_binary_collection(
            label="Photos",
            rel_keys=photos,
            local_dir=photos_dir,
            url_prefix="assets/img/",
            manifest=manifest,
            delay=delay,
            quick=quick,
            force=force,
            check_only=check_only,
            allowed_exts=(".jpg", ".jpeg", ".png", ".webp"),
            excluded_names={"no-image.png"},
        )
        if photo_report["added"] or photo_report["updated"]:
            any_asset_changed = True
        print(
            f"  Summary: {len(photo_report['unchanged'])} unchanged, "
            f"{len(photo_report['added'])} added, "
            f"{len(photo_report['updated'])} updated (hash diff), "
            f"{len(photo_report['orphaned'])} orphaned locally, "
            f"{len(photo_report['failed'])} failed."
        )
        for orphan in photo_report["orphaned"]:
            print(f"    [ORPHAN] Unreferenced local photo: {orphan}")
    else:
        print("\n[3/4] Skipping photos (--skip-photos enabled).")

    # 4. Documents verification/sync
    doc_report = None
    if not skip_docs:
        print(f"\n[4/4] Verifying {len(info_sheets)} Building Information Sheet PDFs against live server...")
        doc_report = sync_binary_collection(
            label="PDFs",
            rel_keys=info_sheets,
            local_dir=doc_dir,
            url_prefix="assets/documents/",
            manifest=manifest,
            delay=delay,
            quick=quick,
            force=force,
            check_only=check_only,
            allowed_exts=(".pdf",),
        )
        if doc_report["added"] or doc_report["updated"]:
            any_asset_changed = True
        print(
            f"  Summary: {len(doc_report['unchanged'])} unchanged, "
            f"{len(doc_report['added'])} added, "
            f"{len(doc_report['updated'])} updated (hash diff), "
            f"{len(doc_report['orphaned'])} orphaned locally, "
            f"{len(doc_report['failed'])} failed."
        )
        for orphan in doc_report["orphaned"]:
            print(f"    [ORPHAN] Unreferenced local PDF: {orphan}")
    else:
        print("\n[4/4] Skipping PDFs (--skip-docs enabled).")

    if not check_only:
        save_manifest(manifest)

        if any_asset_changed or force:
            now_utc = time.gmtime()
            months = [
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December",
            ]
            formatted_date = f"{months[now_utc.tm_mon - 1]} {now_utc.tm_mday}, {now_utc.tm_year}"
            iso_date = time.strftime("%Y-%m-%dT%H:%M:%SZ", now_utc)

            actual_photos = (
                [
                    f for f in os.listdir(photos_dir)
                    if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and f != "no-image.png"
                ]
                if os.path.exists(photos_dir) else []
            )
            actual_docs = (
                [f for f in os.listdir(doc_dir) if f.lower().endswith(".pdf")]
                if os.path.exists(doc_dir) else []
            )

            metadata = {
                "last_synced": iso_date,
                "last_synced_formatted": formatted_date,
                "source_url": BASE_URL,
                "total_buildings": len(buildings),
                "total_photos": len(actual_photos),
                "total_documents": len(actual_docs),
            }
            meta_path = os.path.join(target_dir, "sync_metadata.json")
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2)
            print(f"\n  [METADATA] Updated {meta_path}: {formatted_date} | {len(actual_photos)} photos | {len(actual_docs)} PDF specs")
        else:
            print("\n  [METADATA] No upstream content changes; sync_metadata.json left unchanged (use --force to refresh date).")

        map_view_path = os.path.join(target_dir, "map_view.html")
        if svg_changed or json_changed or not os.path.exists(map_view_path):
            script_map = os.path.join(os.path.dirname(__file__), "create_mobile_map_html.py")
            if os.path.exists(script_map):
                print("\n[*] Rebuilding mobile map HTML and SVG labels from updated station data...")
                subprocess.run([sys.executable, script_map], check=False)

    elapsed = time.time() - start_time
    photo_dl = (photo_report["downloaded_bytes"] if photo_report else 0) / 1024
    doc_dl = (doc_report["downloaded_bytes"] if doc_report else 0) / 1024 / 1024
    print("\n" + "=" * 74)
    print(f" {'Verification' if check_only else 'Sync'} Finished in {elapsed:.1f}s")
    print(f" Catalog changed : {json_changed} | SVG changed : {svg_changed}")
    if photo_report:
        print(f" Photos changed  : {len(photo_report['added']) + len(photo_report['updated'])} ({photo_dl:.1f} KB new/updated)")
    if doc_report:
        print(f" PDFs changed    : {len(doc_report['added']) + len(doc_report['updated'])} ({doc_dl:.2f} MB new/updated)")
    print("=" * 74)
    return True


def main():
    parser = argparse.ArgumentParser(description="Verify and synchronize McMurdo Station Map assets for offline Android use.")
    parser.add_argument("--target-dir", default="app/src/main/assets", help="Target assets directory (default: app/src/main/assets)")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="Delay between requests in seconds (default: 0.05s)")
    parser.add_argument("--skip-photos", action="store_true", help="Skip checking/downloading building photos")
    parser.add_argument("--skip-docs", action="store_true", help="Skip checking/downloading PDF spec sheets")
    parser.add_argument("--quick", action="store_true", help="Use HTTP HEAD (ETag/Last-Modified/Content-Length) + cached SHA-256 instead of downloading every binary for hash comparison")
    parser.add_argument("--check", action="store_true", help="Dry-run check: compare live content/hashes against local assets and report changes without writing files")
    parser.add_argument("--force", action="store_true", help="Force overwrite and metadata refresh even when content matches")

    args = parser.parse_args()
    try:
        sync_assets(
            target_dir=args.target_dir,
            delay=args.delay,
            skip_photos=args.skip_photos,
            skip_docs=args.skip_docs,
            quick=args.quick,
            force=args.force,
            check_only=args.check,
        )
    except KeyboardInterrupt:
        print("\n\n[!] Script stopped by user. Any completed files are saved.")
        print("[!] Re-run the script to resume.")
        sys.exit(0)


if __name__ == "__main__":
    main()
