# Patch lokal

Satu file per modul: `<lang>-<direktori>.patch`, diterapkan dengan
`git apply` ke pohon upstream saat build (path di dalam patch relatif
terhadap root upstream). Patch yang tidak cocok lagi membuat workflow
gagal keras — perbarui patch-nya, jangan diabaikan.

Jangan menaikkan `versionCode` di dalam patch; offset +100 dan revisi
lokal ditangani `scripts/prepare.py` + `scripts/plan.py`.

Saat ini:
- `id-mgkomik.patch` — baseUrl MG Komik ke `https://one.mgkomik.to`
  sebagai `baseUrl { custom(...) }` (bisa diganti user di pengaturan).
