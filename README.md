<div align="center">

# Airflow Sales CI/CD

**Pipeline CI/CD untuk DAG Apache Airflow dengan release berversi dan rollback**

Setiap push ke `main` divalidasi (Black, Flake8, unit test) sebelum di-deploy ke target Docker.

![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-2.10.5-017CEE?logo=apacheairflow&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI%2FCD-2088FF?logo=githubactions&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-13-4169E1?logo=postgresql&logoColor=white)
![Black](https://img.shields.io/badge/code%20style-black-000000)
![Flake8](https://img.shields.io/badge/lint-flake8-blue)

<img src="docs/screenshots/01-pipeline-berhasil.png" alt="Pipeline berhasil" width="85%">

</div>

---

## Daftar Isi

- [Gambaran Umum](#gambaran-umum)
- [Arsitektur](#arsitektur)
- [Alur Pipeline](#alur-pipeline)
- [Fitur Utama](#fitur-utama)
- [Struktur Proyek](#struktur-proyek)
- [Menjalankan Secara Lokal](#menjalankan-secara-lokal)
- [Demonstrasi](#demonstrasi)
- [Keamanan](#keamanan)
- [Hal yang Dipelajari](#hal-yang-dipelajari)

---

## Gambaran Umum

Proyek ini mensimulasikan alur delivery DAG ke platform orkestrasi tanpa server fisik. Target deployment berupa container Docker yang meniru struktur server (`/opt/data-cluster`), dan Airflow membaca DAG langsung dari release yang aktif.

| | |
|---|---|
| **DAG** | `sales_daily_summary` (extract → transform → validate) |
| **Dataset** | `data/sales.csv`, 8 transaksi dalam 3 hari |
| **Hasil** | Total omzet Rp351.000 (146.000 / 121.000 / 84.000) |
| **Validasi** | Black 24.10.0, Flake8 7.1.1, `unittest` (6 test) |
| **Target** | Container Docker dengan release berversi |

---

## Arsitektur

```mermaid
flowchart LR
    DEV([Developer]) -->|git push| GH[(GitHub<br/>repository)]
    GH -->|push ke main| GA

    subgraph GA [GitHub Actions - runner ubuntu-latest]
        direction TB
        V[Job validate<br/>Black · Flake8 · unittest] -->|needs: validate| D[Job deploy<br/>deploy.sh + airflow dags test]
    end

    D -->|buat release| TGT

    subgraph LOCAL [Docker Compose lokal]
        direction TB
        INIT[target-init<br/>root, atur izin sekali] --> TGT
        DEP[deployer<br/>uid 50000] -->|deploy.sh / rollback.sh| TGT
        subgraph TGT [Volume /opt/data-cluster]
            direction TB
            REL[releases/<br/>sha12-id]
            CUR[current → release aktif]
            PREV[previous → release sebelumnya]
        end
        WEB[Airflow webserver] -->|baca dags| CUR
        SCH[Airflow scheduler] -->|baca dags| CUR
        WEB --- PG[(PostgreSQL 13)]
        SCH --- PG
    end

    USER([Browser :8080]) --> WEB
```

**Komponen**

| Komponen | Peran |
|---|---|
| `validate` | Memeriksa format, linting, dan unit test pada setiap push ke `main` |
| `deploy` | Membuat release baru, memverifikasi file, lalu menjalankan `airflow dags test`. Berjalan hanya jika `validate` lulus |
| `target-init` | Berjalan sebagai root sekali untuk mengatur kepemilikan dan izin `/opt/data-cluster` |
| `deployer` | Menjalankan `deploy.sh` dan `rollback.sh` sebagai user non-root (uid 50000) |
| `current` / `previous` | Symlink ke release aktif dan release sebelumnya |
| Airflow | Membaca DAG dari `current/dags` dan `PYTHONPATH` dari `current` |

**Struktur target deployment**

```text
/opt/data-cluster
├── releases/
│   ├── dd5c68358ec4-local-20261127091919   # versi 1
│   ├── 4b61ea16456e-local-20261129102712   # versi 2
│   └── e85225e12191-local-20261204095443   # versi 3
├── current  → releases/<release aktif>
└── previous → releases/<release sebelumnya>
```

---

## Alur Pipeline

```mermaid
flowchart TD
    A([push ke main]) --> B[Black --check]
    B --> C[Flake8]
    C --> D[Unit test]
    D -->|lulus| E[Deploy ke target]
    B -->|gagal| X([Deploy dilewati])
    C -->|gagal| X
    D -->|gagal| X
    E --> F[Verifikasi file release]
    F --> G[airflow dags test]
    G --> H([Release aktif])
```

| Job | Isi |
|---|---|
| `validate` | Python 3.11, Black `--check`, Flake8, `unittest discover` |
| `deploy` | `needs: validate`, `if: github.ref == 'refs/heads/main'`, runner `ubuntu-latest`, target container sementara |

---

## Fitur Utama

- **Validasi otomatis**: format, linting, dan unit test menjadi syarat sebelum deployment.
- **Release berversi**: setiap deploy menjadi folder `releases/<sha12>-<id>` sehingga dapat ditelusuri ke commit.
- **Symlink `current` dan `previous`**: Airflow membaca DAG dari `current/dags` tanpa restart.
- **Rollback**: `scripts/rollback.sh` menukar `current` dan `previous`.
- **Least privilege**: deployment berjalan sebagai uid 50000, direktori target 750, dan token workflow `contents: read`.

---

## Struktur Proyek

```text
.
├── .github/workflows/ci-cd.yml    # workflow validate + deploy
├── dags/sales_daily_dag.py        # DAG TaskFlow
├── src/sales_transform.py         # logika transformasi
├── tests/test_sales_transform.py  # unit test
├── data/sales.csv                 # dataset 8 transaksi
├── scripts/deploy.sh              # buat release dan perbarui symlink
├── scripts/rollback.sh            # tukar current dan previous
└── docker-compose.yaml            # Airflow, Postgres, dan target deployment
```

---

## Menjalankan Secara Lokal

Prasyarat: Docker dan Docker Compose.

```bash
# 1. Inisialisasi database Airflow dan user admin
docker compose run --rm airflow-init

# 2. Deploy release pertama ke target
docker compose run --rm -e GITHUB_SHA=$(git rev-parse HEAD) deployer scripts/deploy.sh

# 3. Jalankan Airflow
docker compose up -d airflow-webserver airflow-scheduler

# 4. (Opsional) Rollback ke release sebelumnya
docker compose run --rm deployer scripts/rollback.sh
```

Buka <http://localhost:8080> lalu jalankan DAG `sales_daily_summary`.

<details>
<summary><b>Validasi lokal sebelum push</b></summary>

```bash
python -m venv .venv && source .venv/bin/activate
pip install black==24.10.0 flake8==7.1.1
black --check . && flake8 . && python -m unittest discover -s tests -v
```

</details>

---

## Demonstrasi

### DAG berjalan di Airflow

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/02-airflow-graph-view.png" alt="Graph view"><br><sub>Graph view: tiga task berstatus success</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/03-log-validate-summary.png" alt="Log validate_summary"><br><sub>Log <code>validate_summary</code>: total_revenue 351000</sub></td>
</tr>
</table>

### Pipeline gagal menahan deployment

Variabel tidak terpakai (F841) membuat Flake8 gagal. Job `validate` merah dan job `deploy` dilewati, sehingga release aktif tidak berubah. Pada percobaan lain, assertion yang sengaja diubah membuat unit test gagal (`351000 != 318000`).

<table>
<tr>
<td align="center" width="33%"><img src="docs/screenshots/04-pipeline-gagal-linting.png" alt="Pipeline gagal linting"><br><sub>Gagal di linting, deploy dilewati</sub></td>
<td align="center" width="33%"><img src="docs/screenshots/05-log-flake8.png" alt="Log Flake8"><br><sub>Log step Flake8</sub></td>
<td align="center" width="33%"><img src="docs/screenshots/06-pipeline-gagal-unit-test.png" alt="Pipeline gagal unit test"><br><sub>Gagal di unit test</sub></td>
</tr>
</table>

### Release berversi dan rollback

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/07-release-current-previous.png" alt="Release current dan previous"><br><sub>Sebelum rollback: <code>current</code> dan <code>previous</code></sub></td>
<td align="center" width="50%"><img src="docs/screenshots/08-setelah-rollback.png" alt="Setelah rollback"><br><sub>Setelah rollback: kedua symlink tertukar</sub></td>
</tr>
</table>

### Branch fitur dan Pull Request

Push ke branch selain `main` tidak memicu deployment. Perubahan masuk lewat Pull Request, lalu pipeline berjalan setelah merge.

<table>
<tr>
<td align="center" width="50%"><img src="docs/screenshots/09-pull-request-merged.png" alt="Pull Request merged"><br><sub>Pull Request berstatus Merged</sub></td>
<td align="center" width="50%"><img src="docs/screenshots/10-riwayat-commit-main.png" alt="Riwayat commit main"><br><sub>Riwayat commit merge di <code>main</code></sub></td>
</tr>
</table>

---

## Keamanan

<table>
<tr>
<td valign="top" width="55%">

| Pemeriksaan | Status |
|---|---|
| Deployment non-root | Ya, uid 50000 |
| Izin `/opt/data-cluster` | Ya, 750 |
| Deploy hanya dari `main` | Ya |
| Deploy menunggu validasi | Ya, `needs: validate` |
| Hak workflow | `contents: read` |
| Token atau private key di kode | Tidak ada |

</td>
<td align="center" valign="top" width="45%"><img src="docs/screenshots/11-user-non-root.png" alt="User non-root"><br><sub>Bukti user non-root dan izin 750</sub></td>
</tr>
</table>

> [!NOTE]
> Password `airflow` pada `docker-compose.yaml` adalah kredensial default untuk lab lokal. Untuk produksi, gunakan GitHub Secrets atau secret manager.

---

## Hal yang Dipelajari

- Menghubungkan commit, workflow run, dan release lewat nama release yang memuat SHA commit.
- Linting tidak cukup menjamin logika benar, sehingga unit test tetap diperlukan.
- Transfer file yang berhasil belum menjamin DAG dapat berjalan, sehingga pipeline menjalankan `airflow dags test`.
- Rollback berbasis symlink hanya mengembalikan kode. Database, data, konfigurasi, dan dependensi image tidak ikut kembali.

> [!IMPORTANT]
> Target deployment pada GitHub Actions berupa container Docker sementara pada runner GitHub-hosted. Proyek ini tidak memakai self-hosted runner maupun VM.

---

<div align="center">

Dibuat untuk mata kuliah **Data Processing Workflow**, PENS

</div>
