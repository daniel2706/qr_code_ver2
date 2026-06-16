# QR Barcode Sticker Generator — Streamlit

Aplikasi lokal untuk membuat dan mencetak QR code secara massal. Setiap serial dibuat sebagai satu halaman PDF berukuran fisik **44 × 54 mm, portrait**, sehingga cocok untuk satu label per stiker.

## Fitur

- Input tabel maksimal 100 serial per batch.
- Paste serial dari Excel/notepad, satu serial per baris.
- Mendukung karakter seperti `AB~HC28562`.
- Preview QR.
- PDF satu halaman per stiker, tepat 44 × 54 mm.
- Pilihan printer Windows.
- Tombol membuka printer properties bawaan driver.
- Print langsung dan download PDF/CSV.
- Data duplikat dalam satu batch otomatis diabaikan.

## Cara menjalankan di Windows

1. Instal Python 3.11 atau 3.12 dan aktifkan pilihan **Add Python to PATH**.
2. Extract folder aplikasi.
3. Double-click `run_app.bat`.
4. Browser akan membuka aplikasi Streamlit secara otomatis.

Alternatif melalui Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Pengaturan printer yang disarankan

Buat atau pilih ukuran kertas pada driver printer:

- Width: **44 mm**
- Height: **54 mm**
- Orientation: **Portrait**
- Scale: **100% / Actual Size**
- Matikan **Fit to Page** atau **Shrink oversized pages**
- Margin printer: gunakan minimum/none apabila didukung printer label

Ukuran PDF sudah benar secara fisik. Namun printer tetap harus memiliki paper/form size 44 × 54 mm agar driver tidak mengubah skala.

## Print langsung

Aplikasi akan mencoba dua metode:

1. **SumatraPDF** — metode yang lebih konsisten. Letakkan file portable `SumatraPDF.exe` dalam folder yang sama dengan `app.py`, atau instal SumatraPDF secara normal.
2. **Windows printto** — fallback melalui aplikasi PDF default di Windows. Hasilnya bergantung pada kemampuan aplikasi PDF tersebut.

`SumatraPDF.exe` tidak disertakan dalam paket ini. Aplikasi tetap dapat membuat dan mengunduh PDF tanpa SumatraPDF.

## Catatan deployment

Pilihan printer dan printer properties hanya bekerja jika Streamlit dijalankan **secara lokal pada komputer Windows yang terhubung ke printer**. Jika aplikasi ditempatkan di server/cloud, browser pengguna tidak dapat mengakses daftar printer lokal secara langsung; gunakan download PDF lalu print dari komputer pengguna.

## Menyembunyikan prefix pada teks label

Aktifkan **Sembunyikan prefix pada teks cetak**, lalu isi prefix, misalnya `AB~`.

Contoh input: `AB~HC28562`

- Isi yang tersimpan di QR: `AB~HC28562`
- Teks yang tercetak di bawah QR: `HC28562`

Prefix hanya dihapus apabila berada tepat di awal serial. Data QR dan file CSV tetap menggunakan nilai lengkap.
