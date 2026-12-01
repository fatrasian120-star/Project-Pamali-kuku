# Short Animasi 2.5D: Kenapa Dilarang Potong Kuku Malam Hari?

Video vertikal 9:16, ±60 detik. Karakter 2D di dunia 3D, kamera bergerak, transisi halus
(dissolve, geser, iris), subtitle kata-per-kata, narasi suara, efek suara, dan musik latar.
Semua dirender otomatis oleh GitHub Actions, jadi HP Anda tidak perlu bekerja berat.

## Cara pakai dari HP (sekali setup)

1. Buat repo baru di GitHub (boleh private).
2. **Add file → Upload files**: unggah `story.json`, `render.py`, `world.py`, `assets.py`,
   `audio.py`, `requirements.txt`, `README.md`.
3. **Add file → Create new file**, ketik nama file persis `.github/workflows/render.yml`,
   lalu tempel isi file `render.yml` dan **Commit**. (Harus di folder itu, kalau tidak, tombol Run tidak muncul.)
4. Buka tab **Actions → Render Short → Run workflow**.
5. Tunggu ±3-6 menit. Buka run yang selesai, gulir ke **Artifacts**, unduh `short-pamali-kuku`
   (berupa ZIP berisi `hasil.mp4`), ekstrak di aplikasi File, lalu unggah ke YouTube Shorts.

Kalau langkah suara gagal, workflow berhenti dan memberi pesan jelas (tidak menghasilkan video bisu).

## Mengubah isi

| Ingin | Ubah |
|---|---|
| Teks narasi | `narasi` di `story.json` (durasi adegan menyesuaikan panjang suara) |
| Suara | `suara.edge` di `story.json`: `id-ID-ArdiNeural` (pria) atau `id-ID-GadisNeural` (wanita); `rate` untuk tempo |
| Rekam suara sendiri | Simpan `vo/scene_01.mp3` ... `vo/scene_09.mp3` di repo, otomatis dipakai |
| Gambar karakter/properti | Unggah PNG transparan ke folder `assets/` dengan nama sama, misalnya `assets/nenek_talk.png` |
| Kamera | `shots` tiap adegan (`from`, `to`, `look_from`, `look_to`; `a`/`b` = bagian narasi 0 sampai 1) |
| Teks di layar | `teks` tiap adegan (`gaya`: hook, judul, seru, kecil) |
| Efek suara | `sfx`: pop, whoosh, snip, tring, chime, cricket, thud |

Nama aset yang bisa diganti: `nenek_` dan `raka_` + (`neutral`, `talk`, `smile`, `annoyed`, `surprised`, `scared`),
serta `pelita`, `lampu_led`, `meja`, `dipan`, `gunting_kuku`, `pisau`, `tangan`, `plester`, `kuku`,
`rumah`, `pohon`, `pagar`, `silang`, `centang`, `seru`, `tanya`.

## Catatan fakta (penting untuk konten edukasi)

- Alasan "penerangan minim + alat tajam" adalah tafsir kearifan lokal yang umum diajukan, **bukan bukti tunggal**.
  Video menandainya sebagai "penjelasan yang diduga".
- Memotong kuku malam hari tidak berbahaya secara medis, dan mitos "pendek umur" tidak punya dasar ilmiah.
- Tambahkan di deskripsi: "Penjelasan ini kearifan lokal yang diduga, bukan klaim medis."

## Uji lokal (opsional, di komputer)

```
pip install -r requirements.txt
python3 render.py --still 3,20,40 --scale 0.5 --no-tts     # lihat beberapa frame
python3 render.py --out hasil.mp4 --size 1080x1920           # video penuh
```
Butuh `ffmpeg` dan font DejaVu Sans Bold.
