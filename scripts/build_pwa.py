#!/usr/bin/env python3
"""
build_pwa.py
------------
Builds the Slim GitHub Pages PWA bundle (no PDFs) directly from the single-source
Android assets and BuildingRepository.kt search configuration.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
from PIL import Image


def extract_kotlin_string_list_map(kotlin_text: str, val_name: str) -> dict[str, list[str]]:
    """Extracts a Kotlin `val <name> = mapOf("key" to listOf("A", "B"), ...)` block."""
    pattern = rf"\b(?:private\s+)?val\s+{re.escape(val_name)}\s*=\s*mapOf\s*\((.*?)\n\s*\)"
    m = re.search(pattern, kotlin_text, re.S)
    if not m:
        raise ValueError(f"Could not find mapOf block for '{val_name}' in BuildingRepository.kt")

    block = m.group(1)
    result: dict[str, list[str]] = {}
    entry_re = re.compile(r'"([^"]+)"\s+to\s+(?:emptyList\(\)|listOf\(([^)]*)\))')
    for entry in entry_re.finditer(block):
        key = entry.group(1)
        items_raw = entry.group(2) or ""
        items = re.findall(r'"([^"]+)"', items_raw)
        result[key] = items
    return result


def generate_pwa_icons(src_logo: str, out_icons_dir: str):
    """Creates iOS apple-touch-icon (opaque square) and PWA manifest icons from usap_logo.png."""
    os.makedirs(out_icons_dir, exist_ok=True)
    shutil.copy2(src_logo, os.path.join(out_icons_dir, "usap_logo.png"))

    emblem = Image.open(src_logo).convert("RGBA")
    specs = [
        ("apple-touch-icon.png", 180, (22, 46, 81, 255), 0.80, False),
        ("icon-192.png", 192, (22, 46, 81, 255), 0.82, True),
        ("icon-512.png", 512, (22, 46, 81, 255), 0.82, True),
    ]
    for filename, size, bg_color, scale, keep_rgba in specs:
        canvas = Image.new("RGBA", (size, size), bg_color)
        inner = int(size * scale)
        resized = emblem.resize((inner, inner), Image.Resampling.LANCZOS)
        offset = (size - inner) // 2
        canvas.paste(resized, (offset, offset), resized)
        out_img = canvas if keep_rgba else canvas.convert("RGB")
        out_img.save(os.path.join(out_icons_dir, filename), "PNG", optimize=True)


def build_pwa(output_dir: str = "_site"):
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    assets_root = "app/src/main/assets"
    repo_kt_path = "app/src/main/java/com/jwidess/mcmurdomap/BuildingRepository.kt"

    # 1. Extract search aliases & category mappings straight from BuildingRepository.kt
    with open(repo_kt_path, "r", encoding="utf-8") as f:
        repo_kt = f.read()

    search_config = {
        "aliases": extract_kotlin_string_list_map(repo_kt, "aliases"),
        "categoryBuildings": extract_kotlin_string_list_map(repo_kt, "categoryBuildings"),
    }

    out_json_dir = os.path.join(output_dir, "assets", "json")
    os.makedirs(out_json_dir, exist_ok=True)
    with open(os.path.join(out_json_dir, "search_config.json"), "w", encoding="utf-8") as f:
        json.dump(search_config, f, indent=2)

    # 2. Copy Slim assets (HTML, JSON, favicon, compass, building photos — excluding PDFs & unused legacy web files)
    for rel in [
        "map_view.html",
        "sync_metadata.json",
        "favicon.ico",
        "assets/json/mcm-map-data.json",
        "assets/img/compass.svg",
        "assets/img/no-image.png",
    ]:
        src = os.path.join(assets_root, rel)
        dst = os.path.join(output_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)

    src_photos = os.path.join(assets_root, "assets", "img", "buildings")
    dst_photos = os.path.join(output_dir, "assets", "img", "buildings")
    os.makedirs(dst_photos, exist_ok=True)
    photo_urls = []
    for fname in sorted(os.listdir(src_photos)):
        if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and fname != "no-image.png":
            shutil.copy2(os.path.join(src_photos, fname), os.path.join(dst_photos, fname))
            photo_urls.append(f"./assets/img/buildings/{fname}")

    # 3. Generate PWA & Apple Touch Icons
    generate_pwa_icons(
        "app/src/main/res/drawable-xxxhdpi/usap_logo.png",
        os.path.join(output_dir, "icons"),
    )

    # 4. Copy PWA HTML + Manifest + .nojekyll
    shutil.copy2("pwa/index.html", os.path.join(output_dir, "index.html"))
    shutil.copy2("pwa/manifest.webmanifest", os.path.join(output_dir, "manifest.webmanifest"))
    with open(os.path.join(output_dir, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    # 5. Compute deterministic content hash for Service Worker cache busting
    hasher = hashlib.sha256()
    total_bytes = 0
    file_count = 0
    for root, _, files in os.walk(output_dir):
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            rel_path = os.path.relpath(fp, output_dir).replace("\\", "/")
            hasher.update(rel_path.encode("utf-8"))
            with open(fp, "rb") as rf:
                data = rf.read()
                hasher.update(data)
                total_bytes += len(data)
                file_count += 1

    cache_version = f"mcmurdo-map-slim-{hasher.hexdigest()[:12]}"
    core_urls = [
        "./",
        "./index.html",
        "./map_view.html",
        "./manifest.webmanifest",
        "./sync_metadata.json",
        "./favicon.ico",
        "./assets/json/mcm-map-data.json",
        "./assets/json/search_config.json",
        "./assets/img/compass.svg",
        "./assets/img/no-image.png",
        "./icons/apple-touch-icon.png",
        "./icons/icon-192.png",
        "./icons/icon-512.png",
        "./icons/usap_logo.png",
    ]

    with open("pwa/sw.js", "r", encoding="utf-8") as f:
        sw_template = f.read()

    sw_rendered = (
        sw_template
        .replace("__CACHE_VERSION__", cache_version)
        .replace("__CORE_URLS__", json.dumps(core_urls, indent=2))
        .replace("__ASSET_URLS__", json.dumps(photo_urls, indent=2))
    )
    sw_path = os.path.join(output_dir, "sw.js")
    with open(sw_path, "w", encoding="utf-8") as f:
        f.write(sw_rendered)

    total_bytes += os.path.getsize(sw_path)
    file_count += 1

    print("=" * 68)
    print(" Built McMurdo Station Map Slim PWA Successfully!")
    print(f" Output directory : {os.path.abspath(output_dir)}")
    print(f" Cache version    : {cache_version}")
    print(f" Aliases loaded   : {len(search_config['aliases'])}")
    print(f" Precache items   : {len(core_urls)} core + {len(photo_urls)} photos")
    print(f" Total bundle size: {total_bytes / 1024 / 1024:.2f} MB ({file_count} files)")
    print("=" * 68)


def main():
    parser = argparse.ArgumentParser(description="Build McMurdo Station Map Slim PWA for GitHub Pages.")
    parser.add_argument("--output", default="_site", help="Output directory (default: _site)")
    args = parser.parse_args()
    build_pwa(args.output)


if __name__ == "__main__":
    main()
