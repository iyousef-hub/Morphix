# Morphix — full knowledge (version 1.14.0, Dec 2026)

Owner: Yousef A. Alghamdi (GitHub `iyousef-hub`). A local-first file toolkit in **Python + PySide6** (Qt). Nothing is uploaded.
Select files in Finder / Explorer / a Linux file manager, press **⌘⇧M (Mac) / Ctrl+Shift+M**, and the **Action Hub** shows the
tools for that kind of file. **Studio** is the full window. Arabic and English interface (language change restarts the app).

## Look and feel

- Dark navy theme: window `#0B182C`, inputs/lists `#122943`, alt `#16304F`, button `#163657`, text `#E9F4FF`, muted `#8EA6C4`,
  accent `#287BE2` (hub accent default `#3896FF`, blue). Font IBM Plex Sans Arabic (`assets/fonts`). Logo: blue "M" tile
  (`assets/morphix_logo.svg/png`, `morphix.ico`). Tagline "Your file toolkit", signed "By Yousef".
- **Studio window** (1110×755, min 880×610): left sidebar — logo + "Morphix", WORKSPACE: *Files & tools*, *Show the Action Hub*;
  SETTINGS: *Action Hub appearance, Keyboard shortcut, Add-ons, Language, About & contact*; a green "RUNNING IN THE BACKGROUND"
  card ("Closing Studio keeps the Action Hub and shortcut working") and *Close Studio*. Main: heading "Your files" with a
  "PRIVATE & OFFLINE" badge; a blue banner "Your files, one shortcut away. Select files anywhere, then press Ctrl + Shift + M"
  with **Customize the Action Hub**; button row **Add files · Remove selected · Clear list · All tools…** and on the right
  **Scan · From my phone · QR code** (they fold into one menu when narrow); two panels — *Files* (drop area, "N files" chip)
  and *Tools for these files* (scrollable list of tool buttons with icons; select files in the list to work on them only);
  an *Activity* strip with progress bar and status ("Everything stays on your computer").
- **Action Hub** (formerly Quick Wheel): a frameless overlay at the cursor, shapes **wheel, square, rectangle, bar**; centre
  shows "Morphix" and the selection ("2 PDF"); up to N tool slices with icon + short label (e.g. Merge to PDF, Merge + Compress,
  Sign, OCR, Compress, Extract text). "All tools" opens a grouped searchable window (★ pins a tool); *Show all tools* option makes
  the wheel two rings. Settings (Preferences dialog, 7 pages: Action Hub, File actions, Keyboard shortcut, Startup &
  background, Add-ons, Language, About): size 220–440, background opacity 25–95, edge glow, opening animation, accent colour,
  which tools appear per file kind, shortcut recorder, autostart.
- Lives in the menu bar / tray (helper process hosts the hub, global shortcut and tray menu). Studio runs as a separate process
  (v1.4.7 isolation); jobs run in `worker_process.py` through `conversion_job.py`.

## Tools (action key → label)

PDF: merge (with drag ordering; PDF+image mixes), merge+compress, extract range / separate into parts, compress (`optimize_pdf`),
crop margins, rotate, remove/extract pages, organize pages (thumbnails), sign (draw/upload/saved signature), PDF→PNG/JPG,
PDF→Word, **PDF→EPUB / images→one EPUB / EPUB→PDF** (`epub_engine.py`; keys `pdf_epub`, `images_epub`, `epub_pdf`; profile `ebook_single/multi`; `EpubDialog` in action_dialogs; language detection + RTL books), extract text (auto OCR), OCR to txt, searchable PDF, visual PDF editor. Images: convert PNG/JPG/WebP, HEIC→JPG,
compress, resize, rotate, grayscale, crop, combine into PDF, OCR, remove background, signature, read QR, scan as document,
visual crop/rotate editor. Office→PDF (LibreOffice or Microsoft Office), merge to one PDF, Excel tools (fit sheets, CSV, split,
merge, CSV→Excel). Video/audio: convert/merge, extract audio, PowerPoint-ready MP4/M4A, trim (keep a part, **remove** a part and join the rest, or **split** into equal pieces; exact or fast), **compress**
(recommended / strength slider / target size like 25 MB, two-pass H.264), speech→text (faster-whisper, offline, resumable
chunks). Archives: ZIP, TAR.GZ (RAR only with a licensed encoder). Document scanner — live camera (`scan_camera.py`: OpenCV on the main thread, outline drawn live, `AutoCapture` takes the page when the sheet is still and sharp, shots saved with their corners), pictures for every look, Mark up & crop tab (pen / highlighter / eraser strokes in `page['marks']`, `page['crop']`, mirror, copy page, retake), many photos → one PDF (4-corner detection by edges + straight-line fitting so pale paper on a pale table works; looks Enhanced / Magic colour / Original / Gray / B&W (Sauvola) / Soft B&W / Pencil; brightness, contrast, sharpness, fine straighten, auto-straighten, trim margins; A4/A5/Letter/Legal, margins, ID card; outputs PDF, pictures or recognized text),
**phone→computer over Wi-Fi with QR** (no internet, 8 MB resumable pieces, up to 64 GB), QR maker/reader (links, text, Wi-Fi,
contact; PNG/SVG/PDF).
`PROFILES` in `quickwheel.py` maps selection kind (pdf_single, pdf_multi, pdf_image_mix, image_single/multi, video/audio
single/multi, office, excel_single/multi, docs_mix, mixed) → ordered tool list; `WHEEL_LABELS` gives short label + icon kind;
`ACTIONS` in `main.py` has the full names; `supported_actions(paths)` decides what shows.
- **Add-ons** (downloaded once, then offline; `addons.py`): speech models fast/accurate/best, background-removal models,
  OCR Standard (Tesseract, built in, Arabic+English), Accurate OCR Latin and Arabic (PaddleOCR via ONNX, ≈8 MB Arabic),
  Math formulas→LaTeX (≈170 MB), LibreOffice (≈350 MB, link).

## Code map

`main.py` (Studio window, `ACTIONS`, `APP_VERSION`), `quickwheel.py` (hub window, selection reading, hotkeys, tray, controller,
`PROFILES`), `hub_panel.py`, `wheel_preferences.py`, `studio_layout.py` (Studio UI), `studio_host.py`, `theme.py`, `ui_kit.py`,
`engine_core.py` + `*_engine.py` (pdf/office/ocr/scan/background/transcription/tools/docs), `core_ops.py`, `tools_library.py`,
`i18n.py` (+`i18n_ar.py`, English strings wrapped in `tr()`), `native_hotkeys.py`, `windows_hotkeys.py`, `linux_hotkeys.py`,
`linux_integration.py` (AppImage, Nautilus Scripts/Nemo/Dolphin, autostart), `phone_transfer.py`, `scan_*`, `qr_*`,
`signature_dialog.py`, `visual_editor.py`, `addons.py`, `doctor_*.py` (engine status), `branding.py`, `desktop_presence.py`.
Tests: `python -m pytest -q tests` (engines; GUI needs the real OS). Offscreen screenshot: `pip install PySide6-Essentials`,
`QT_QPA_PLATFORM=offscreen`, `theme.apply(app)`, `main.Window().grab().save(...)`.
Note: README.md is stale (still says 1.5.0); `CHANGELOG.md` is the real history (v1.12.0 compression + All tools; v1.10.0
scanner/phone/QR; v1.9.0 signatures/organize/PowerPoint media/trim/PDF→Word/accurate OCR; v1.8.0 Linux; v1.7 background removal and
Excel; v1.6 Action Hub + Arabic; v1.5 speech).

## Build and release

- Version: `VERSION` file **and** `APP_VERSION` in `main.py`; release notes in `.github/release-notes.md` (new features + fixes in
  plain words + the 4-system download table); then a `v<version>` tag or Actions → Release → Run workflow.
- Workflows: `build-macos.yml` (Apple Silicon `macos-latest`, Intel `macos-15-intel`), `build-windows.yml`, `build-linux.yml`
  (AppImage), `build-msix.yml` (Microsoft Store), `release.yml` (all four), `release-notes.yml`. Local scripts
  `Build_Morphix_Mac.command`, `Build_Morphix_Windows.bat`, `Build_Morphix_Linux.sh`, `Launch_Morphix_Mac.command`.
- Licences: PyMuPDF (AGPL), Tesseract data, FFmpeg, LibreOffice — see `THIRD_PARTY_LICENSES.md`.
- Sandbox limits are the same as for CEsim (branch push ok; tags/force/branch-delete blocked; PR + squash merge + workflow
  dispatch through `gh api`).


## OCR (1.12)
`ocr_engine.py`: `prepare_image` (text height normalised to ~36 px lines, shadows divided out, denoise, deskew, white margin) → PyMuPDF Tesseract words → `_lines_from_words` rebuilds logical Arabic order (word order, reversed-letter fix, Latin runs) → skipped lines read one by one (`_best_strip_text`, several scales, majority) → optional second reading from a black-and-white copy. `ocr_layer_pdf` writes an invisible Arabic-safe text layer (IBM Plex Sans Arabic, `right_to_left=True` per Arabic word) used by searchable PDF and the scanner. Test sets: `tests/test_v112_ocr.py`, `test_v112_scan.py`, `test_v112_epub.py`.


## Scanner 1.13 notes
`scan_engine`: `render_geometry` (corners → turn → mirror → fine angle → trim → crop) then `apply_filter` then `draw_marks` (strokes are fractions of the page, so preview and file match). `look_previews` feeds the picture buttons. Strokes are valid only for the page shape they were drawn on (`marks_key` = `_geo_key(page)`); changing corners/turn/crop drops them. `scan_camera.CameraDialog` reads frames with `cv2.VideoCapture` on the main thread (QtMultimedia is in PySide6-Addons, not Essentials, so it is not used); macOS needs `NSCameraUsageDescription` (added in the build), the Store build declares `webcam`. Camera cannot be tested in CI: tests fake the capture object.


## 1.14 notes — stability and trim
- **Never block the interface thread.** `ui_async.run_async(owner, fn, done)` runs slow work (FFmpeg probes, thumbnails, Explorer selection on Windows) in a pool thread and calls `done(result, error)` on the GUI thread. Use `QImage`, never `QPixmap`, in workers. `TrimDialog` reads the file and makes its preview pictures this way (debounced, stale results dropped by a generation counter).
- `transcription_engine.engine_installed()` is a cheap `find_spec` check for the Add-ons page and dialogs; `engine_available()` really imports `faster_whisper` (slow) and is only for the job that transcribes. Importing it on the UI thread froze Windows ("Not responding").
- `hang_watch.py`: a heartbeat timer + watcher thread; if the window stops answering for 5 s it writes all thread stacks to the log (Windows `%LOCALAPPDATA%\Morphix\logs`), so a freeze report names the exact call.
- Trim: `tools_engine.trim_media(..., mode='keep'|'remove'|'split', every=seconds)`. Remove and split always re-encode (stream copy cuts only at keyframes and gives wrong lengths); Fast mode exists only for *keep*. Options: `trim_mode`, `trim_every`, `trim_exact`.
- Logo: navy tile `#0B1F4D`, M `#78C0F0`, bars `#D5E8EE` (`assets/morphix_logo.svg` → PNG 1024 + ICO; macOS iconset and MSIX tiles are made from the PNG by the workflows).
