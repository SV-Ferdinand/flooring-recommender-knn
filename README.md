# 🏗️ Sistem Rekomendasi Material Lantai Berbasis Budget

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit-1F5C4A?style=for-the-badge&logo=streamlit&logoColor=white)](https://flooring-recommender-knn.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-KNN-F7931E?style=flat-square&logo=scikit-learn&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Interactive%20Charts-3F4F75?style=flat-square&logo=plotly&logoColor=white)

Aplikasi web interaktif untuk membantu konsumen memilih material penutup lantai secara objektif dan transparan berdasarkan **budget per m²**, **fungsi ruangan**, dan **durabilitas minimum**.

Projek ini menggabungkan **Rule-Based Hard Filter** (aturan kelayakan fisik & area indoor/outdoor) dengan **Weighted K-Nearest Neighbors (KNN)** pada **26 varian material lantai** dari 9 kategori.

👉 **Coba Live Demo:** [https://flooring-recommender-knn.streamlit.app/](https://flooring-recommender-knn.streamlit.app/)

---

## ✨ Fitur Utama

- **Filter Kelayakan Ruangan Otomatis (*Hard Filter*):** Menyaring material berdasarkan kebutuhan fisik tiap ruangan (`Kamar Mandi`, `Dapur`, `Garasi`, `Teras`, `Kamar Utama`, `Ruang Tamu`), termasuk atribut `Outdoor_OK` agar material khusus *indoor* tidak direkomendasikan di area *outdoor*.
- **2 Mode Prioritas Rekomendasi:**
  - **Paling pas budget:** Mencari material yang paling dekat dengan budget pilihan pengguna.
  - **Paling hemat (*best value*):** Menggeser titik *query* harga ke kandidat termurah yang tetap lolos syarat ruangan & durabilitas.
- **Transparansi Biaya & Kalkulator RAB:** Memecah **Total Biaya/m²** menjadi `Harga Material + Biaya Jasa + Biaya Perekat`, lalu otomatis menghitung estimasi total biaya sesuai **luas ruangan (m²)**.
- **Pros & Cons + Panduan Skor:** Menampilkan kelebihan, kekurangan teknis bawaan kategori, serta panduan arti skor `WR, M, D, SR, TR` (skala 1–10).
- **Visualisasi Interaktif (Plotly):**
  - *Stacked Bar Chart* perbandingan rincian biaya (vs garis budget).
  - *Radar Chart* perbandingan 5 skor fisik.
  - *Scatter Plot* peta ruang fitur KNN (`Total_Biaya_m2` vs `M`) lengkap dengan titik *query* dan batas toleransi.
- **Katalog 26 Material yang Bisa Dicari:** Tabel lengkap dengan fitur pencarian nama material.

---

## 🧠 Arsitektur & Alur Sistem

```mermaid
flowchart TD
    A(["Mulai"]) --> B[/"Input: Budget/m², Luas m², Ruangan, Durabilitas Min., Mode"/]
    B --> C[("Katalog 26 Material (data/materials.csv)")]
    C --> D{"Hard Filter: Syarat Ruangan, D ≥ Min., Total Biaya ≤ Batas Budget"}
    D -- "0 kandidat" --> E["Tampilkan saran naikkan budget / turunkan durabilitas"]
    D -- "Ada kandidat" --> F["StandardScaler.transform() (fit pada seluruh 26 data)"]
    F --> G["Feature Weighting: kalikan √[w_harga, 1.0]"]
    G --> H["Weighted KNN (Euclidean) → Ambil Top-3 terdekat"]
    H --> I[/"Tampilkan Kartu Rekomendasi, RAB Ruangan, Pros/Cons & Grafik"/]
    I --> J(["Selesai"])
```

### Kenapa Pakai `√w` (Akar Kuadrat) untuk Bobot?

Di sistem ini, KNN digunakan sebagai ***content-based similarity search*** (bukan klasifikasi *supervised*) pada 2 fitur: `Total_Biaya_m2` dan `M` (kemudahan perawatan, dengan target ideal `10`).

Karena `StandardScaler` di-*fit* pada seluruh katalog terlebih dahulu, skala rupiah dan skala 1–10 menjadi sebanding tanpa berubah-ubah per ruangan. Pada jarak Euclidean:

$$d(x, y) = \sqrt{w_1 (z_{\text{biaya}} - q_{\text{biaya}})^2 + w_2 (z_M - q_M)^2}$$

Agar bobot efektif di dalam akar benar-benar **3 : 1** (bukan **9 : 1**), vektor fitur yang sudah di-*scale* dikalikan dengan **`np.sqrt([weight_harga, 1.0])`**, sehingga saat dikuadratkan oleh rumus Euclidean nilainya kembali tepat menjadi `[weight_harga, 1.0]`.

---

## 🛡️ Aturan Filter Ruangan (*Hard Constraint*)

Semua ruangan juga disaring dengan `D >= durabilitas_minimum` dan `Total_Biaya_m2 <= budget_m2 × (1 + toleransi)`.

| Ruangan | Syarat Fisik Minimal |
| :--- | :--- |
| **Kamar Mandi** | `WR ≥ 8` dan `SR ≥ 8` |
| **Dapur** | `WR ≥ 7` |
| **Garasi** | `TR ≥ 8` dan `D ≥ 8` |
| **Teras** | `WR ≥ 7`, `SR ≥ 7`, dan `Outdoor_OK == 1` |
| **Kamar Utama & Ruang Tamu** | Hanya syarat durabilitas minimum dari input |

**Keterangan skor (1–10, makin tinggi makin baik):**
- **WR** (*Water Resistance*): Ketahanan terhadap air dan lembap.
- **M** (*Maintenance*): Kemudahan perawatan harian.
- **D** (*Durability*): Keawetan / daya tahan jangka panjang.
- **SR** (*Slip Resistance*): Daya cengkeram / tidak licin.
- **TR** (*Traffic Resistance*): Ketahanan terhadap lalu lintas padat / beban.

---

## 📁 Struktur Folder

```text
flooring-recommender-knn/
├── .streamlit/
│   └── config.toml          # Konfigurasi tema warna & toolbar Streamlit
├── assets/
│   └── images/              # 26 tekstur representatif lokal (800×400 JPEG)
├── data/
│   └── materials.csv        # Dataset 26 varian material lantai
├── src/
│   └── recommender.py       # Engine AI (loader, scaler, hard filter, weighted KNN, pros/cons)
├── app.py                   # Antarmuka web Streamlit + visualisasi Plotly
├── requirements.txt         # Daftar dependensi Python
└── README.md
```

---

## 🚀 Cara Menjalankan secara Lokal

```bash
# 1. Clone repository
git clone https://github.com/SV-Ferdinand/flooring-recommender-knn.git
cd flooring-recommender-knn

# 2. Buat & aktifkan virtual environment
python -m venv .venv
# Linux / macOS / WSL:
source .venv/bin/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1

# 3. Install dependensi
pip install -r requirements.txt

# 4. Jalankan aplikasi
streamlit run app.py
```

Aplikasi akan terbuka otomatis di `http://localhost:8501`.

---

## 📌 Catatan Data & Keterbatasan

- **Estimasi harga:** Angka `Harga_Material`, `Biaya_Jasa`, dan `Biaya_Perekat` pada `materials.csv` dikonversi dari rentang referensi ke nilai tengah (*midpoint*) untuk kebutuhan prototipe. Untuk rentang bertanda `+` (mis. `Rp400k–1.2jt+`), batas atas menggunakan angka tercetak; rentang asli tetap ditampilkan pada kolom `Range_Harga_Ref`.
- **Skor fisik (1–10):** Merupakan kurasi internal tim berdasarkan literatur dan karakteristik umum material (bukan hasil uji laboratorium).
- **Gambar tekstur:** Diambil dari pustaka tekstur bebas lisensi (*CC0*: Poly Haven, ambientCG) serta Wikimedia Commons sebagai ilustrasi representatif (bukan foto merek produk tertentu).
- **Evaluasi model:** Karena model bekerja sebagai pencari kemiripan pada katalog (*similarity search*) tanpa label riwayat pilihan pengguna nyata, metrik klasifikasi seperti *Accuracy* atau *F1-Score* tidak digunakan.
- **Keterbatasan Euclidean simetris:** Pada mode *Paling pas budget*, selisih lebih murah dan lebih mahal dianggap sama jaraknya. Keterbatasan ini diatasi dengan batas toleransi *overbudget* yang dapat diatur serta opsi mode *Paling hemat*.

---

## 🛠️ Tech Stack

- **Python** — bahasa utama
- **Pandas & NumPy** — manipulasi data & pembobotan vektor
- **scikit-learn** — `StandardScaler` & `NearestNeighbors`
- **Streamlit** — antarmuka web & deployment
- **Plotly** — visualisasi interaktif
