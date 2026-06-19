# Download Center Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Menambahkan halaman web baru `/download-center` untuk workflow yt download, scrape + download, dan epidemic download dengan job runner dan log viewer terpisah dari UI akun.

**Architecture:** Pertahankan `accounts_ui.py` khusus akun/upload/log upload. Tambahkan `download_ui.py` sebagai modul FastAPI page baru, dan `download_jobs.py` sebagai runner background terpusat untuk job yt single, yt bulk, scrape-only, scrape+download, dan epidemic download. Job menulis file metadata + log ke folder khusus agar bisa dipoll/read dari front.

**Tech Stack:** FastAPI, server-rendered HTML, Python stdlib (`subprocess`, `json`, `pathlib`, `uuid`), existing `downloader.py`, `chart_scraper.py`, `brainwave-rain/download_epidemic.py`, pytest.

---

### Task 1: Create job storage helpers

**Objective:** Menyediakan fondasi penyimpanan status/log job download yang reusable.

**Files:**
- Create: `src/yt_project/download_jobs.py`
- Test: `tests/test_download_jobs.py`

**Step 1: Write failing test**
- Test helper membuat direktori job root di `result/download-jobs/`
- Test helper menghasilkan `job_id`, `job.json`, `job.log`
- Test helper bisa read/update status job

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_download_jobs.py`
Expected: FAIL — module/function belum ada.

**Step 3: Write minimal implementation**
- Buat dataclass metadata job
- Tambah helper:
  - `jobs_root(project_root)`
  - `create_job(...)`
  - `update_job(...)`
  - `read_job(...)`
  - `list_jobs(...)`

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_download_jobs.py`
Expected: PASS

---

### Task 2: Add process launcher for download jobs

**Objective:** Menjalankan job download/scrape/epidemic di background dengan log file terhubung.

**Files:**
- Modify: `src/yt_project/download_jobs.py`
- Test: `tests/test_download_jobs.py`

**Step 1: Write failing test**
- Test command builder per job type (`yt-single`, `yt-bulk`, `scrape`, `scrape-bulk`, `epidemic`)
- Test launcher menulis pid dan status `running`

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_download_jobs.py`
Expected: FAIL

**Step 3: Write minimal implementation**
- Tambah command builder yang memanggil `python -m yt_project ...` atau wrapper epidemic
- Tambah `launch_job(...)` dengan `subprocess.Popen`
- Tulis stdout/stderr ke `job.log`

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_download_jobs.py`
Expected: PASS

---

### Task 3: Build `/download-center` page

**Objective:** Menyediakan halaman utama baru untuk semua workflow download.

**Files:**
- Create: `src/yt_project/download_ui.py`
- Test: `tests/test_download_ui.py`

**Step 1: Write failing test**
- GET `/download-center` menampilkan section:
  - YT single download
  - YT bulk download
  - Scrape chart
  - Scrape + download
  - Epidemic download
- Page responsive dan punya viewport meta

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py::test_download_center_page_renders`
Expected: FAIL

**Step 3: Write minimal implementation**
- Buat route GET `/download-center`
- Render form compact/mobile-friendly
- Tambah nav balik ke dashboard akun

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py::test_download_center_page_renders`
Expected: PASS

---

### Task 4: Wire form submissions to job runner

**Objective:** Form page baru benar-benar membuat job background.

**Files:**
- Modify: `src/yt_project/download_ui.py`
- Test: `tests/test_download_ui.py`

**Step 1: Write failing test**
- POST single download membuat job type `yt-single`
- POST scrape+download membuat job type `scrape-bulk`
- POST epidemic membuat job type `epidemic`
- Response redirect ke log/job page

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py -k create_job`
Expected: FAIL

**Step 3: Write minimal implementation**
- Tambah POST routes:
  - `/download-center/yt-single`
  - `/download-center/yt-bulk`
  - `/download-center/scrape`
  - `/download-center/scrape-bulk`
  - `/download-center/epidemic`
- Tiap route panggil `create_job` + `launch_job`

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py -k create_job`
Expected: PASS

---

### Task 5: Add download log viewer pages

**Objective:** User bisa membaca log semua download job dari front, termasuk open in new tab.

**Files:**
- Modify: `src/yt_project/download_ui.py`
- Test: `tests/test_download_ui.py`

**Step 1: Write failing test**
- GET `/logs/download` menampilkan daftar job
- GET `/logs/download?job_id=...` menampilkan detail log tertentu
- Dashboard `/download-center` punya link/tab baru ke log viewer

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py -k logs`
Expected: FAIL

**Step 3: Write minimal implementation**
- Tambah listing jobs + filter type/status
- Tambah detail log viewer
- Tampilkan `job.json`, status, log contents

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_download_ui.py -k logs`
Expected: PASS

---

### Task 6: Integrate main app routing

**Objective:** Accounts UI dan Download UI hidup berdampingan dalam satu FastAPI app.

**Files:**
- Modify: `src/yt_project/accounts_ui.py`
- Modify: `src/yt_project/cli.py`
- Test: `tests/test_account_manager.py`
- Test: `tests/test_download_ui.py`

**Step 1: Write failing test**
- Root/dashboard akun punya link ke `/download-center`
- App gabungan tetap melayani route lama + route baru

**Step 2: Run test to verify failure**
Run: `./.venv/bin/python -m pytest -q tests/test_account_manager.py tests/test_download_ui.py`
Expected: FAIL

**Step 3: Write minimal implementation**
- Register route download-center dari app utama
- Tambah link nav antar page

**Step 4: Run test to verify pass**
Run: `./.venv/bin/python -m pytest -q tests/test_account_manager.py tests/test_download_ui.py`
Expected: PASS

---

### Task 7: Final verification

**Objective:** Memastikan semua flow lama tetap aman dan route baru stabil.

**Files:**
- Verify only

**Step 1: Run focused suites**
Run:
```bash
./.venv/bin/python -m pytest -q tests/test_download_jobs.py tests/test_download_ui.py tests/test_account_manager.py
```
Expected: PASS

**Step 2: Run full suite**
Run:
```bash
./.venv/bin/python -m pytest -q
```
Expected: PASS

**Step 3: Manual smoke checks**
- Start UI
- Open `/download-center`
- Open `/logs/download`
- Verify responsive rendering and links

**Step 4: Restart long-running UI process**
- kill old process
- restart accounts/download combined UI

---

## Notes
- Keep `accounts_ui.py` focused on account/upload concerns; add only routing/nav integration there.
- Do not directly mutate existing downloader/chart logic unless needed; prefer wrapping existing commands via background jobs first.
- Keep forms compact/mobile-first.
- Use tab baru (`target="_blank"`) for log/detail pages where useful.
