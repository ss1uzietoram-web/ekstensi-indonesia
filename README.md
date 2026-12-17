# Ekstensi Indonesia — extension store Mihon

Store ekstensi Mihon (0.20.1+) milik sendiri, berisi salinan ekstensi
Indonesia dari [keiyoushi/extensions-source](https://github.com/keiyoushi/extensions-source)
(Apache-2.0) yang dibangun dan ditandatangani ulang oleh CI repo ini,
dengan patch lokal seperlunya.

**Fase 1 (sekarang): hanya MG Komik**, diperbaiki ke domain
`https://one.mgkomik.to` (versi Keiyoushi masih mengarah ke
`web1.mgkomik.cc`). Domainnya memakai `baseUrl { custom(...) }`, jadi
bisa diganti sendiri di pengaturan ekstensi kalau MGKomik pindah lagi.

**Fase 2 (nanti): semua ekstensi khusus Indonesia** disalin ke store
yang sama — link store, kunci penandatangan, dan repo tidak berubah.
Lihat bagian "Rencana fase 2" di bawah.

## Cara pakai di Mihon

> `index.json` di repo ini awalnya placeholder kosong; workflow
> mengisinya pada build pertama yang berhasil (setelah secrets
> keystore diisi). Tambahkan store ke Mihon setelah build pertama hijau.

Tambahkan store ini di **More → Settings → Browse → Extension store → Add**:

```
https://raw.githubusercontent.com/ss1uzietoram-web/ekstensi-indonesia/main/index.json
```

Store Keiyoushi tetap ditambahkan untuk ekstensi lain:

```
https://github.com/keiyoushi/extensions/raw/repo/index.pb
```

Catatan penting:

- MG Komik akan muncul **dua kali** di daftar ekstensi (dari Keiyoushi
  dan dari store ini, dibedakan label store-nya: "Keiyoushi" vs "ID").
  Pasang yang dari store ini.
- Karena tanda tangan APK-nya berbeda dari Keiyoushi, MG Komik versi
  Keiyoushi harus **di-uninstall dulu** sebelum memasang versi ini,
  kalau tidak Android menolaknya (`INSTALL_FAILED_UPDATE_INCOMPATIBLE`).
- Library, riwayat, dan progres baca **tetap nyambung**: source id-nya
  sama (`385263422541320229`), yang berubah hanya domainnya. Yang
  hilang hanya pengaturan ekstensi. Buat backup dulu sebelum pindah
  (**More → Settings → Data and storage → Create backup**) buat jaga-jaga.
- Update berikutnya diambil Mihon dari store yang kuncinya cocok dengan
  yang terpasang, jadi MG Komik hanya akan update dari store ini.
- Di fase 2 nanti, hal yang sama berlaku untuk semua ekstensi
  Indonesia: yang lama dari Keiyoushi di-uninstall dulu, lalu dipasang
  dari sini; library tetap nyambung karena source id sama, dan
  ekstensi Indonesia akan muncul dobel bila store Keiyoushi juga aktif.

## Cara kerja

Repo ini **tidak menyimpan salinan kode upstream**. Setiap run,
`.github/workflows/build.yml`:

1. Clone `keiyoushi/extensions-source` (shallow).
2. `scripts/prepare.py` menyalin infra build (`core`, `compiler`,
   `stub`, `lint-rules`, `common`, `gradle`, `lib`, `lib-multisrc`)
   dan modul di daftar `MODULES` (fase 1: `src/id/mgkomik` saja),
   menerapkan `patches/*.patch` dengan `git apply`, lalu menaikkan
   `versionCode` modul sebesar **+100** (+ revisi lokal bila perlu)
   supaya versi store ini selalu di atas versi Keiyoushi.
3. `scripts/plan.py` membandingkan manifest modul dengan `state.json`
   (state terbit terakhir). Jadwal **harian** hanya build bila
   versionCode upstream, patch, isi modul, atau infra berubah.
   Push ke `main` dan `workflow_dispatch` selalu build.
4. Build `assembleRelease` + `lintRelease`, sign dengan keystore dari
   Actions secrets, verifikasi fingerprint dengan `apksigner`.
5. Publish APK ke GitHub Release `mgkomik-v<versionName>`, generate
   `index.json` (format store Mihon 0.20.1+, `signingKey` dari
   fingerprint APK asli) dan `state.json`, lalu commit balik ke
   `main` dengan `[skip ci]` + `paths-ignore` supaya tidak loop.

Patch yang tidak cocok lagi dengan upstream membuat workflow **gagal
keras** di langkah prepare — itu disengaja, supaya patch diperbaiki
manual dan tidak diam-diam terlewat.

## Menambah patch baru

1. Buat file `patches/<lang>-<direktori>.patch`, misalnya
   `patches/id-mgkomik.patch`. Isinya diff unified dengan path relatif
   terhadap root upstream (`--- a/src/id/mgkomik/...`,
   `+++ b/src/id/mgkomik/...`). Cara termudah: ubah file di clone
   upstream lokal, lalu `git diff > patches/id-mgkomik.patch`.
2. Jangan ikut menaikkan `versionCode` di patch — offset +100 dan
   revisi lokal ditangani otomatis oleh `prepare.py`/`plan.py`.
3. Push. Workflow build ulang modul yang kena patch dan menaikkan
   revisi lokalnya, jadi versi terbit tetap lebih tinggi dari yang
   sudah terpasang.

## Kunci penandatangan (keystore)

Secrets yang dibutuhkan (Settings → Secrets and variables → Actions).
Workflow berhenti dengan pesan jelas bila ada yang belum diisi:

| Secret | Isi |
|---|---|
| `SIGNING_KEY` | file keystore `.jks` dalam base64 (`base64 -w0 signingkey.jks`) |
| `KEY_STORE_PASSWORD` | password keystore |
| `ALIAS` | alias kunci |
| `KEY_PASSWORD` | password kunci |

Buat keystore **sekali** dan **simpan cadangannya di luar GitHub**
(password manager / drive pribadi). Kalau kunci ini hilang, ekstensi
yang sudah terpasang tidak bisa di-update lagi — semua user harus
uninstall dan pasang ulang dengan kunci baru.

```bash
keytool -genkeypair -keystore signingkey.jks -alias ekstensi-indonesia \
  -keyalg RSA -keysize 2048 -validity 10000
base64 -w0 signingkey.jks   # hasilnya masuk secret SIGNING_KEY
```

Jangan commit file `.jks` atau password-nya ke repo, dan jangan
kirim lewat chat.

## Rencana fase 2: semua ekstensi Indonesia

Tanpa ganti repo, link, atau kunci:

1. Di `scripts/prepare.py`, daftar `MODULES` diperluas dari
   `["id/mgkomik"]` menjadi semua direktori `src/id/*` upstream
   (96 modul saat ini) plus `en/pornhwa18` (package `.id.` yang
   modulnya di `src/en`, source-nya berlabel bahasa Inggris) —
   total 97 ekstensi, sama dengan katalog Keiyoushi.
2. `plan.py`/`state.json` sudah per-package; deteksi perubahan
   menjadi per modul, dan build memakai matrix chunk (mis. 12 job
   paralel) supaya build pertama 97 modul tidak satu job raksasa.
   Run harian sesudahnya hanya membangun modul yang berubah.
3. Release menjadi satu release per run berisi APK yang berubah;
   `index.json` digenerate dari state semua modul (yang tidak
   berubah menunjuk APK release lama).
4. Ikon per ekstensi menunjuk raw upstream
   `src/id/<modul>/res/mipmap-xhdpi/ic_launcher.png` (semua modul
   punya, kecuali `kanzenin` yang tidak punya ikon — pakai ikon
   store sebagai fallback).
5. Patch tambahan tinggal ditambah sebagai file baru di `patches/`.

## Lisensi dan atribusi

Kode ekstensi dan infrastruktur build berasal dari
[keiyoushi/extensions-source](https://github.com/keiyoushi/extensions-source),
berlisensi Apache-2.0. Repo ini hanya berisi patch, skrip build, dan
metadata store; kode upstream diambil saat build dan tidak disalin
ke sini.
