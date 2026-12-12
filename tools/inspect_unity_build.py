#!/usr/bin/env python3
"""Inventory a Unity game folder without copying or modifying game assets.

The report contains paths, sizes, extension counts and common Unity build markers.
It deliberately does not extract, decode or redistribute proprietary game content.
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

MARKERS = {
    "Unity Mono managed assemblies": [
        "Managed/Assembly-CSharp.dll",
        "Managed/UnityEngine.CoreModule.dll",
        "Managed/mscorlib.dll",
    ],
    "Unity IL2CPP": [
        "GameAssembly.dll",
        "il2cpp_data/Metadata/global-metadata.dat",
        "Data/il2cpp_data/Metadata/global-metadata.dat",
    ],
    "Unity Windows player": [
        "UnityPlayer.dll",
    ],
    "Unity data": [
        "globalgamemanagers",
        "resources.assets",
        "boot.config",
    ],
}

INTERESTING_EXTENSIONS = {
    ".dll", ".exe", ".assets", ".bundle", ".manifest", ".resource",
    ".resS", ".bank", ".bytes", ".json", ".dat", ".shader", ".txt",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game_dir", type=Path, help="Root directory of the extracted game")
    parser.add_argument("--out", type=Path, default=Path("unity-inventory.json"))
    args = parser.parse_args()

    root = args.game_dir.expanduser().resolve()
    if not root.is_dir():
        parser.error(f"Not a directory: {root}")

    files = [p for p in root.rglob("*") if p.is_file()]
    ext_counts = collections.Counter(p.suffix.lower() or "<no extension>" for p in files)
    total_bytes = sum(p.stat().st_size for p in files)

    lower_paths = {p.relative_to(root).as_posix().lower(): p for p in files}
    marker_hits = {}
    for group, markers in MARKERS.items():
        found = []
        for marker in markers:
            key = marker.lower()
            matches = [rel for rel in lower_paths if rel.endswith(key) or rel == key]
            found.extend(matches[:5])
        marker_hits[group] = sorted(set(found))

    managed_dlls = sorted(
        rel for rel in lower_paths
        if "/managed/" in f"/{rel}" and rel.endswith(".dll")
    )
    interesting = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if p.suffix.lower() in INTERESTING_EXTENSIONS or p.name.lower() in {
            "globalgamemanagers", "boot.config"
        }:
            interesting.append({
                "path": rel,
                "size_bytes": p.stat().st_size,
            })
    interesting.sort(key=lambda item: item["path"].lower())

    mono = bool(managed_dlls or marker_hits["Unity Mono managed assemblies"])
    il2cpp = bool(marker_hits["Unity IL2CPP"])
    if mono and il2cpp:
        backend = "mixed_or_uncertain"
    elif mono:
        backend = "mono_indicators_found"
    elif il2cpp:
        backend = "il2cpp_indicators_found"
    else:
        backend = "not_detected_from_common_markers"

    report = {
        "schema_version": 1,
        "root_name": root.name,
        "file_count": len(files),
        "total_size_bytes": total_bytes,
        "backend_assessment": backend,
        "marker_hits": marker_hits,
        "managed_dll_count": len(managed_dlls),
        "managed_dlls": managed_dlls[:500],
        "extension_counts": dict(sorted(ext_counts.items())),
        "interesting_files": interesting[:5000],
        "notes": [
            "This is a structural inventory, not a complete Unity asset analysis.",
            "Absence of a marker does not prove that a backend or asset type is absent.",
            "No game file contents are embedded in this report.",
        ],
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Files: {len(files)}")
    print(f"Total size: {total_bytes:,} bytes")
    print(f"Backend assessment: {backend}")
    print(f"Managed DLLs: {len(managed_dlls)}")
    print(f"Report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
