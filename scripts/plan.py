#!/usr/bin/env python3
"""Putuskan apakah perlu build, berdasarkan modules.json vs state.json.

Build diperlukan bila salah satu berubah dibanding state terbit:
- versionCode upstream modul (sync harian mengikuti Keiyoushi),
- hash patch lokal modul,
- hash isi modul/tema,
- hash infra build (mis. extensionLib naik),
- belum pernah terbit (state kosong),
- atau --force (push manual / workflow_dispatch).

Revisi lokal: versi terbit = versionCode upstream + 100 + revisi.
Revisi naik 1 bila rebuild terjadi TANPA kenaikan versionCode upstream
(patch/isi/infra berubah), supaya versi terbit selalu lebih tinggi dari
yang sudah terpasang di HP dan Release lama tidak tertimpa. Bila
versionCode upstream naik, revisi kembali ke 0.

Output: baris key=value ke stdout dan, bila ada, ke $GITHUB_OUTPUT:
  should_build=true|false
  revision=<angka>
  reason=<teks>
"""
import argparse
import json
import os
import pathlib


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modules", type=pathlib.Path, default=pathlib.Path("modules.json"))
    ap.add_argument("--state", type=pathlib.Path, default=pathlib.Path("state.json"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    manifest = json.loads(args.modules.read_text())
    state = (
        json.loads(args.state.read_text())
        if args.state.is_file()
        else {"extensions": {}}
    )
    published = state.get("extensions", {})

    reasons = []
    revision = 0
    # Fase 1 satu modul; logika per modul sama untuk fase 2.
    for info in manifest["modules"]:
        prev = published.get(info["packageName"])
        if prev is None:
            reasons.append(f"{info['module']} belum pernah terbit")
            continue
        upstream_bumped = info["upstreamVersionCode"] != prev["upstreamVersionCode"]
        if upstream_bumped:
            reasons.append(
                f"{info['module']} versionCode upstream "
                f"{prev['upstreamVersionCode']} -> {info['upstreamVersionCode']}"
            )
        changed_local = (
            info["patchHash"] != prev.get("patchHash", "")
            or info["contentHash"] != prev.get("contentHash", "")
            or manifest["infraHash"] != state.get("infraHash", "")
        )
        if changed_local and not upstream_bumped:
            reasons.append(f"{info['module']} patch/isi/infra berubah")
            revision = max(revision, prev.get("revision", 0) + 1)
        elif not upstream_bumped:
            revision = max(revision, prev.get("revision", 0))

    should_build = bool(reasons) or args.force
    if args.force and not reasons:
        reasons.append("dipaksa (push/workflow_dispatch)")
        # Build paksa tanpa perubahan tidak menaikkan revisi; publish.py
        # akan menolak menimpa Release yang sama, jadi naikkan revisi
        # hanya bila sudah pernah terbit.
        if published:
            revision += 1

    out = {
        "should_build": str(should_build).lower(),
        "revision": str(revision),
        "reason": "; ".join(reasons) if reasons else "tidak ada perubahan",
    }
    for key, value in out.items():
        print(f"{key}={value}")
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a") as fh:
            for key, value in out.items():
                fh.write(f"{key}={value}\n")


if __name__ == "__main__":
    main()
