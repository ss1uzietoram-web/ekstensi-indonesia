#!/usr/bin/env python3
"""Tulis index.json (store Mihon) + state.json setelah build berhasil.

Membaca metadata hasil build plugin Keiyoushi
(<work>/src/id/mgkomik/build/keiyoushi-source-info.json) dan environment:
  APK_URL                 URL publik APK di GitHub Release
  SIGNING_KEY_FINGERPRINT SHA-256 sertifikat, lowercase hex tanpa titik dua
  REVISION                revisi lokal dari scripts/plan.py
  REPO                    owner/nama repo, mis. ss1uzietoram-web/ekstensi-indonesia

index.json format NetworkExtensionStore (Mihon 0.20.1+), sama seperti
katalog Keiyoushi versi JSON: tanpa key "meta", versionCode dan source
id sebagai string. Fase 2: extensionList diisi dari state semua modul,
bukan hanya modul yang baru dibangun.
"""
import argparse
import json
import os
import pathlib
import sys

CONTENT_WARNING = {
    1: "CONTENT_WARNING_SAFE",
    2: "CONTENT_WARNING_MIXED",
    3: "CONTENT_WARNING_NSFW",
}
STORE_NAME = "Ekstensi Indonesia"
STORE_BADGE = "ID"
ICON_URL = (
    "https://raw.githubusercontent.com/keiyoushi/extensions-source/main/"
    "src/id/mgkomik/res/mipmap-xhdpi/ic_launcher.png"
)


def require(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"ERROR: {name} is not set")
    return value


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True, type=pathlib.Path)
    ap.add_argument("--modules", type=pathlib.Path, default=pathlib.Path("modules.json"))
    ap.add_argument("--state", type=pathlib.Path, default=pathlib.Path("state.json"))
    ap.add_argument("--index", type=pathlib.Path, default=pathlib.Path("index.json"))
    args = ap.parse_args()

    manifest = json.loads(args.modules.read_text())
    info = manifest["modules"][0]
    meta_path = (
        args.work / "src" / info["lang"] / info["dir"] / "build/keiyoushi-source-info.json"
    )
    meta = json.loads(meta_path.read_text())

    fingerprint = require("SIGNING_KEY_FINGERPRINT").lower().replace(":", "")
    if len(fingerprint) != 64:
        sys.exit("ERROR: SIGNING_KEY_FINGERPRINT must be 64 hex chars")
    apk_url = require("APK_URL")
    repo = os.environ.get("REPO", "ss1uzietoram-web/ekstensi-indonesia")
    revision = int(os.environ.get("REVISION", "0"))

    sources = []
    for source in meta["sources"]:
        entry = {
            "id": str(source["id"]),
            "name": source["name"],
            "language": source["lang"],
            "homeUrl": source["baseUrl"],
        }
        if source.get("mirrorUrls"):
            entry["mirrorUrls"] = source["mirrorUrls"]
        sources.append(entry)

    extension = {
        "name": meta["name"],
        "packageName": meta["packageName"],
        "resources": {"apkUrl": apk_url, "iconUrl": ICON_URL},
        "extensionLib": meta["extensionLib"],
        "versionCode": str(meta["versionCode"]),
        "versionName": meta["versionName"],
        "contentWarning": CONTENT_WARNING[meta["contentWarning"]],
        "sources": sources,
    }
    store = {
        "name": STORE_NAME,
        "badgeLabel": STORE_BADGE,
        "signingKey": fingerprint,
        "contact": {"website": f"https://github.com/{repo}"},
        "iconUrl": ICON_URL,
        "extensionList": {"extensions": [extension]},
    }
    args.index.write_text(json.dumps(store, indent=2, ensure_ascii=False) + "\n")

    state = {
        "upstreamCommit": manifest["upstreamCommit"],
        "infraHash": manifest["infraHash"],
        "extensions": {
            meta["packageName"]: {
                "module": info["module"],
                "upstreamVersionCode": info["upstreamVersionCode"],
                "publishedVersionCode": meta["versionCode"],
                "versionName": meta["versionName"],
                "revision": revision,
                "patchHash": info["patchHash"],
                "contentHash": info["contentHash"],
                "apkUrl": apk_url,
            }
        },
    }
    args.state.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    print(f"index.json + state.json ditulis untuk {meta['name']} {meta['versionName']}")


if __name__ == "__main__":
    main()
