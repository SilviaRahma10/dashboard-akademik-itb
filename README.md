# Dashboard Akademik (Streamlit)

Replika dashboard Power BI untuk tiga domain: **Mahasiswa Mendaftar**, **Mahasiswa Aktif**, dan **Mahasiswa Lulusan** (6 halaman, filter Fakultas/Prodi/tahun, KPI dengan goal).

## 1. Ekspor data dari Power BI (sekali saja)

1. Buka `dahsboard-project-akademik-visdat.pbix` di Power BI Desktop.
2. Buka **DAX query view** (ikon di sisi kiri), atau sambungkan **DAX Studio** (gratis) ke model yang sama.
3. Dari `export_queries.dax`, jalankan **satu kueri per kali** (ada 8, diberi judul `1) ... 8)`).
4. Ekspor hasil tiap kueri ke CSV dan simpan di folder `data/` dengan nama persis:

| Kueri | File |
|---|---|
| 1 | `data/pendaftar.csv` |
| 2 | `data/pendaftar_provinsi.csv` |
| 3 | `data/pendaftar_sekolah.csv` |
| 4 | `data/pendaftar_desil.csv` |
| 5 | `data/akademik.csv` |
| 6 | `data/akademik_ips.csv` |
| 7 | `data/akademik_ditempuh.csv` |
| 8 | `data/lulusan.csv` |

Semua data bersifat agregat atau anonim (tanpa NIM dan ID pendaftar), jadi aman untuk repositori publik. Nama kolom seperti `tabel[Kolom]` dirapikan otomatis oleh `app.py`.

## 2. Jalankan di komputer

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 3. Publish agar bisa diakses siapa pun

1. Buat repositori GitHub **publik**, lalu unggah `app.py`, `requirements.txt`, dan folder `data/` berisi 8 CSV.
2. Buka https://share.streamlit.io, login dengan GitHub, klik **Create app**.
3. Pilih repositori, branch `main`, file utama `app.py`, lalu **Deploy**.

Aplikasi gratis akan "tidur" bila lama tidak dikunjungi. Buka link sehari sebelum sesi penilaian agar aktif.

## Catatan perbedaan dengan Power BI

- Nilai KPI memakai periode terakhir (tahun atau semester terakhir) yang terpilih, sama seperti kartu KPI di Power BI.
- Grafik asal sekolah dihitung dari 50 sekolah terbanyak (yang ditampilkan 12 teratas).
- Grafik status akademik per prodi memakai rata-rata mahasiswa per semester, karena data diagregasi per semester.
