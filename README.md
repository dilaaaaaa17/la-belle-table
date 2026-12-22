# La Belle Table — French Restaurant & Bar

Aplikasi web restoran berbasis Flask dan SQLite untuk tugas Secure Containerized Application.

## Fitur
- Landing page dan katalog menu Prancis.
- Login dengan password hashing (`werkzeug.security`).
- Role-based access control: admin dan user/kasir.
- Admin dapat menambah, mengubah, dan menghapus menu.
- User yang login dapat membuat pesanan.
- Pengunjung dapat mengirim reservasi meja.
- CSRF token untuk seluruh form POST.
- Security response headers, cookie session HttpOnly dan SameSite.
- Docker berjalan menggunakan user non-root dan memiliki healthcheck.

## Menjalankan secara lokal (PowerShell)
1. Buat virtual environment: `py -m venv .venv`
2. Aktifkan: `.venv\Scripts\Activate.ps1`
3. Install: `pip install -r requirements.txt`
4. Salin `.env.example` menjadi `.env`.
5. Ganti `SECRET_KEY`, `ADMIN_PASSWORD`, dan `USER_PASSWORD` dengan nilai rahasia milikmu sendiri.
6. Jalankan: `py app.py`
7. Buka `http://127.0.0.1:5000`.

## Menjalankan dengan Docker
Buat `.env` berdasarkan `.env.example`, lalu isi credential yang kuat. Jalankan:

```powershell
docker build -t la-belle-table .
docker run -d --name la-belle-table `
  --env-file .env `
  -p 5000:5000 `
  -v label-belle-data:/app/data `
  --read-only `
  --tmpfs /tmp:rw,noexec,nosuid,size=64m `
  --cap-drop=ALL `
  --security-opt no-new-privileges:true `
  la-belle-table
```

Periksa container:
```powershell
docker ps
docker logs la-belle-table
docker inspect --format='{{.Config.User}}' la-belle-table
```

Buka `http://localhost:5000`.

Untuk menghentikan dan menghapus container:
```powershell
docker stop la-belle-table
docker rm la-belle-table
```

## Akun
Akun awal dibuat dari environment variable `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `USER_USERNAME`, dan `USER_PASSWORD`. Password disimpan dalam bentuk hash. Jangan masukkan `.env` ke GitHub.

## Catatan keamanan
- `COOKIE_SECURE=false` diperlukan untuk pengujian lokal melalui HTTP. Ubah menjadi `true` jika aplikasi sudah berjalan melalui HTTPS.
- Data SQLite disimpan pada volume Docker `/app/data`.
- `.env` tidak disalin ke Docker image dan harus disediakan saat container dijalankan.
- Aplikasi ini untuk praktikum dan bukan sistem produksi.

## Struktur proyek
```text
la-belle-table-project/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .env.example
├── README.md
├── data/
├── static/
│   └── css/
│       └── style.css
└── templates/
```
