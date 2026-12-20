# Dashboard Akademik (Streamlit)

Replika dashboard Power BI untuk tiga domain: **Mahasiswa Mendaftar**, **Mahasiswa Aktif**, dan **Mahasiswa Lulusan** (6 halaman, filter Fakultas/Prodi/tahun, KPI dengan goal).

## 1. Ekspor data dari Power BI (sekali saja)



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
