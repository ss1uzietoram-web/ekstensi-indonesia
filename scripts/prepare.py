#!/usr/bin/env python3
"""Siapkan pohon build dari clone upstream keiyoushi/extensions-source.

Repo ini tidak menyimpan salinan kode upstream. Workflow clone upstream
(shallow) ke direktori sementara, lalu skrip ini:

1. Menyalin infra build + modul ekstensi Indonesia saja ke --work:
   modul di daftar MODULES (fase 1: `src/id/mgkomik` saja).
   Karena hanya modul itu yang disalin, `loadAllIndividualExtensions()`
   di settings.gradle.kts upstream memuat tepat modul-modul tersebut.
2. Menerapkan patches/*.patch dengan `git apply`. Patch yang tidak cocok
   lagi dengan upstream membuat skrip GAGAL (exit != 0) supaya workflow
   berhenti dan patch diperbaiki manual, bukan diam-diam terlewat.
3. Menaikkan `versionCode` setiap modul sebesar VERSION_OFFSET (+100)
   supaya versi store ini selalu di atas versi Keiyoushi. Transformasi
   menuntut tepat satu baris `versionCode = <angka>` per modul; format
   lain membuat skrip gagal keras.
4. Menulis modules.json: manifest per modul (package, versi upstream,
   versi terbit dasar, hash isi modul+tema, hash patch, ikon ada/tidak)
   yang dipakai scripts/plan.py untuk deteksi perubahan.

Pemakaian:
  python3 scripts/prepare.py --upstream /path/clone --work /path/build \
      --patches patches --out modules.json
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

VERSION_OFFSET = 100

# Modul yang dibangun store ini. Format: "<lang>/<direktori>".
# Fase 1: MG Komik saja. Fase 2 (salinan semua ekstensi Indonesia):
# ganti daftar ini dengan semua direktori src/id upstream plus
# "en/pornhwa18" (package .id. yang modulnya di src/en) — mekanisme
# patch, offset versi, state, dan index tidak berubah.
MODULES = ["id/mgkomik"]

# Infra yang disalin apa adanya dari upstream.
INFRA_DIRS = ["core", "compiler", "stub", "lint-rules", "common", "gradle", "lib", "lib-multisrc"]
INFRA_FILES = [
    ".editorconfig",
    "build.gradle.kts",
    "settings.gradle.kts",
    "gradle.properties",
    "gradlew",
    "gradlew.bat",
    "ktlintCodeStyle.xml",
    "LICENSE",
]

VERSION_CODE_RE = re.compile(r"^(\s*versionCode\s*=\s*)(\d+)(\s*)$", re.M)
NAME_RE = re.compile(r'^\s*name\s*=\s*"([^"]+)"', re.M)
PKG_RE = re.compile(r'^\s*pkgName\s*=\s*"([^"]+)"', re.M)
THEME_RE = re.compile(r'^\s*theme\s*=\s*"([^"]+)"', re.M)
BASE_VERSION_RE = re.compile(r"^\s*baseVersionCode\s*=\s*(\d+)", re.M)


def fail(msg: str) -> None:
    sys.exit(f"ERROR: {msg}")


def hash_tree(root: pathlib.Path) -> str:
    """Hash isi direktori (path relatif + isi file), abaikan build/."""
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "build" in path.relative_to(root).parts:
            continue
        h.update(str(path.relative_to(root)).encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def copy_tree(src: pathlib.Path, dst: pathlib.Path) -> None:
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("build", ".gradle"),
    )


def parse_module(work: pathlib.Path, lang: str, dirname: str) -> dict:
    module_dir = work / "src" / lang / dirname
    gradle_file = module_dir / "build.gradle.kts"
    if not gradle_file.is_file():
        fail(f"modul {lang}/{dirname} tidak punya build.gradle.kts")
    text = gradle_file.read_text()

    matches = VERSION_CODE_RE.findall(text)
    if len(matches) != 1:
        fail(
            f"{lang}/{dirname}: ditemukan {len(matches)} baris "
            "'versionCode = <angka>', diharapkan tepat 1. "
            "Format upstream berubah; periksa manual."
        )
    module_version = int(matches[0][1])

    name_match = NAME_RE.search(text)
    if not name_match:
        fail(f"{lang}/{dirname}: baris name = \"...\" tidak ditemukan")

    pkg_match = PKG_RE.search(text)
    package = "eu.kanade.tachiyomi.extension." + (
        pkg_match.group(1) if pkg_match else f"{lang}.{dirname}"
    )

    theme_match = THEME_RE.search(text)
    theme = theme_match.group(1) if theme_match else None
    theme_base = 0
    theme_hash = ""
    if theme:
        theme_dir = work / "lib-multisrc" / theme
        theme_gradle = theme_dir / "build.gradle.kts"
        if not theme_gradle.is_file():
            fail(f"{lang}/{dirname}: tema lib-multisrc/{theme} tidak ditemukan")
        base_match = BASE_VERSION_RE.search(theme_gradle.read_text())
        if not base_match:
            fail(f"lib-multisrc/{theme}: baseVersionCode tidak ditemukan")
        theme_base = int(base_match.group(1))
        theme_hash = hash_tree(theme_dir)

    upstream_version = theme_base + module_version
    icon_rel = f"src/{lang}/{dirname}/res/mipmap-xhdpi/ic_launcher.png"
    return {
        "module": f"{lang}/{dirname}",
        "lang": lang,
        "dir": dirname,
        "name": name_match.group(1),
        "packageName": package,
        "theme": theme,
        "upstreamVersionCode": upstream_version,
        # Versi dasar terbit; plan.py menambah revisi lokal bila perlu.
        "basePublishedVersionCode": upstream_version + VERSION_OFFSET,
        "contentHash": hashlib.sha256(
            (hash_tree(module_dir) + theme_hash).encode()
        ).hexdigest(),
        "iconPath": icon_rel,
        "iconExists": (work / icon_rel).is_file(),
        "patchHash": "",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", required=True, type=pathlib.Path)
    ap.add_argument("--work", required=True, type=pathlib.Path)
    ap.add_argument("--patches", type=pathlib.Path, default=pathlib.Path("patches"))
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("modules.json"))
    ap.add_argument(
        "--revision",
        type=int,
        default=0,
        help="revisi lokal tambahan di atas offset (dari scripts/plan.py)",
    )
    ap.add_argument(
        "--manifest-only",
        action="store_true",
        help="salin + patch + tulis manifest, tanpa transformasi versionCode",
    )
    ap.add_argument(
        "--apply-version",
        action="store_true",
        help="hanya transformasi versionCode di pohon --work yang sudah disiapkan",
    )
    args = ap.parse_args()

    if args.apply_version:
        manifest = json.loads(args.out.read_text())["modules"]
        for info in manifest:
            gradle_file = args.work / "src" / info["lang"] / info["dir"] / "build.gradle.kts"
            text = gradle_file.read_text()
            new_text, count = VERSION_CODE_RE.subn(
                lambda m: f"{m.group(1)}{int(m.group(2)) + VERSION_OFFSET + args.revision}{m.group(3)}",
                text,
                count=1,
            )
            if count != 1:
                fail(f"{info['module']}: transformasi versionCode gagal")
            gradle_file.write_text(new_text)
            print(
                f"{info['module']}: versionCode upstream {info['upstreamVersionCode']}"
                f" -> terbit {info['upstreamVersionCode'] + VERSION_OFFSET + args.revision}"
            )
        return

    upstream, work = args.upstream, args.work
    if not (upstream / "src/id").is_dir():
        fail(f"{upstream} bukan clone keiyoushi/extensions-source (src/id tidak ada)")
    if work.exists() and any(work.iterdir()):
        fail(f"direktori kerja {work} tidak kosong")
    work.mkdir(parents=True, exist_ok=True)

    for name in INFRA_DIRS:
        copy_tree(upstream / name, work / name)
    for name in INFRA_FILES:
        src = upstream / name
        if src.is_file():
            shutil.copy2(src, work / name)

    modules = list(MODULES)

    for module in modules:
        lang, dirname = module.split("/", 1)
        src = upstream / "src" / lang / dirname
        if not src.is_dir():
            fail(f"modul {module} tidak ada di upstream")
        copy_tree(src, work / "src" / lang / dirname)

    # Terapkan patch lokal. Nama file: patches/<lang>-<direktori>.patch,
    # path di dalam patch relatif terhadap root upstream (a/src/... b/src/...).
    patch_hashes: dict[str, str] = {}
    if args.patches.is_dir():
        for patch in sorted(args.patches.glob("*.patch")):
            stem = patch.stem
            if "-" not in stem:
                fail(f"nama patch {patch.name} harus <lang>-<direktori>.patch")
            lang, dirname = stem.split("-", 1)
            module = f"{lang}/{dirname}"
            if module not in modules:
                fail(f"patch {patch.name} untuk modul {module} yang tidak ikut dibangun")
            result = subprocess.run(
                ["git", "apply", "--check", str(patch.resolve())],
                cwd=work,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                fail(
                    f"patch {patch.name} tidak cocok lagi dengan upstream:\n"
                    f"{result.stderr.strip()}\n"
                    "Perbarui patch-nya manual, jangan diabaikan."
                )
            subprocess.run(
                ["git", "apply", str(patch.resolve())], cwd=work, check=True
            )
            patch_hashes[module] = hashlib.sha256(patch.read_bytes()).hexdigest()
            print(f"patch diterapkan: {patch.name}")

    # Manifest dihitung SEBELUM transformasi versionCode, supaya
    # upstreamVersionCode adalah versi asli upstream.
    manifest = []
    for module in modules:
        lang, dirname = module.split("/", 1)
        info = parse_module(work, lang, dirname)
        info["patchHash"] = patch_hashes.get(module, "")
        manifest.append(info)

    packages = [m["packageName"] for m in manifest]
    if len(packages) != len(set(packages)):
        fail("packageName duplikat antar modul Indonesia")

    if not args.manifest_only:
        for info in manifest:
            gradle_file = work / "src" / info["lang"] / info["dir"] / "build.gradle.kts"
            text = gradle_file.read_text()
            new_text, count = VERSION_CODE_RE.subn(
                lambda m: f"{m.group(1)}{int(m.group(2)) + VERSION_OFFSET + args.revision}{m.group(3)}",
                text,
                count=1,
            )
            if count != 1:
                fail(f"{info['module']}: transformasi versionCode gagal")
            gradle_file.write_text(new_text)

    # Hash infra: perubahan di sini (mis. extensionLib naik) memicu
    # rebuild semua modul di plan.py.
    infra_hash = hashlib.sha256()
    for name in INFRA_DIRS:
        infra_hash.update(hash_tree(work / name).encode())

    commit = ""
    result = subprocess.run(
        ["git", "-C", str(upstream), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        commit = result.stdout.strip()

    args.out.write_text(
        json.dumps(
            {
                "upstreamCommit": commit,
                "infraHash": infra_hash.hexdigest(),
                "modules": manifest,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
    print(f"{len(manifest)} modul disiapkan di {work}")
    print(f"manifest: {args.out}")


if __name__ == "__main__":
    main()
