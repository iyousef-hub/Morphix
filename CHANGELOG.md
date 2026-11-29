## v1.12.0 — EPUB books, accurate Arabic + English OCR, a better scanner

- **EPUB**: PDF → EPUB (reflowable text or fixed pages), several images / PDFs → one EPUB, EPUB → PDF (A5, A4,
  Letter or Kindle page size, contents kept as bookmarks). EPUB 3 with an EPUB 2 table of contents for older Kindles,
  cover, pictures, running headers and page numbers removed, two-column pages read column by column, paragraphs rebuilt
  from lines, chapters from the PDF outline (or the biggest headings). Language detection for Arabic, Persian, Urdu,
  Hebrew, Latin-script languages, Russian, Ukrainian, Greek, Hindi, Bengali, Thai, Chinese, Japanese and Korean;
  right-to-left books get `dir="rtl"` and a right-to-left page progression, and every paragraph has its own direction.
  Fixes for text that PDFs store badly: lam-alef ligatures, Arabic stuck to numbers or Latin words, ligatures such as ﬂ.
- **OCR**: pictures are prepared first (size normalised to a readable text height, shadows divided out, noise removed,
  tilt corrected, white margin); the reading order of Arabic lines is rebuilt from word positions (it used to come out
  reversed); reversed letters in mixed Arabic + English lines are corrected; lines the page reader skipped are read one
  by one at several sizes; short or doubtful results are read a second time from a black-and-white copy. Searchable PDF
  and the scanner now write the hidden text layer word by word in logical order (Arabic search works).
- **Scanner**: sheet finding by straight-line fitting and edge support (pale paper on a pale table); looks Magic colour,
  Soft black & white, Pencil & light ink; Black & white uses a Sauvola local threshold; brightness, contrast, sharpness
  and fine straighten per page; automatic text straightening; trim empty margins; A5 and Legal; margin choice; text
  file output.

## v1.11.0 — Video & audio compression, all tools in the hub

- **Compress video and audio** (one file or many): *Recommended* (CRF 24, up to 1080p, AAC 128k), *Choose the
  strength* (0–100 slider: quality, resolution and audio bitrate step down together) or *Target size* — every file
  ends up at or under a size such as 25 MB, whatever it was. Target size uses two-pass H.264 and picks the largest
  picture size that stays clear for the budget (lower frame rate and mono sound only when the budget is very small);
  if a result is still over the limit it is redone a little smaller. Files already under the size are kept as they
  are. Audio becomes AAC (.m4a), or MP3 when it was MP3. A live five-step meter and a plain message show the expected
  quality (Excellent → Very poor) and the estimated size of each file while you adjust.
- **All tools window**: “All tools” in the hub lists every tool for the selected files, grouped, with search. Click to
  run; ★ pins or unpins a tool in the hub for that kind of file.
- **Show all tools**: an option (in that window and in Settings → File actions) that puts every tool in the hub,
  in every shape, when the shortcut is pressed. The wheel switches to two rings and grows; square, rectangle and bar
  grids add columns and rows.
- Short labels and icons for Rotate, Crop, Remove pages, Extract pages and Grayscale.

## v1.10.0 — Document scanner, phone → computer over Wi-Fi, QR codes

- **Scan documents**: photos of paper become clean, straight pages. Morphix finds the sheet's four corners, undoes
  the camera's perspective (true page proportions, snapped to A4 / Letter / ID-card size), trims table edges and
  removes shadows. Drag a corner to fix it, with a magnifier for precise placement. Looks: Enhanced, Original colours,
  Grayscale, Black & white (1-bit, smallest file). Pages can be reordered, rotated and removed. Saves one PDF (A4,
  Letter or the photo's shape; High / Balanced / Small quality) with searchable Arabic + English text, or one picture
  per page. **ID card** layout puts front and back on one sheet at the real card size.
- **From my phone**: scan a QR code with the phone's camera; a small page opens in the phone's browser to take
  photos or send photos, videos and any documents, which arrive on the computer over the same Wi-Fi — no internet,
  no app. Full quality (byte-for-byte), original file dates, 8 MB resumable pieces for big videos (up to 64 GB),
  two files at a time, free-space check, screen kept awake on the phone. On iPhone the page explains how to keep
  originals (picker → Options/⚙︎ → Format → Current). The page exists only while the window is open, its address
  carries a random key, names are made safe and nothing is overwritten. Received files open in the Action Hub
  (or Studio), or go straight into the scanner.
- **QR codes**: links (Google Drive, OneDrive, websites…), text, Wi-Fi networks and contact cards. Rounded, dots or
  classic squares, your colours, transparent background, a logo in the middle and a caption. Each code is read back
  before you save it (PNG, SVG or PDF) or copy it. Cloud links get a reminder to share them with "Anyone with the link".
- **Read QR codes and barcodes** in pictures.

## v1.9.0 — Signatures, page organizer, PowerPoint media, trim, PDF → Word, accurate OCR

- **Sign PDFs and images**: draw your signature (ink colour, thickness, undo), upload a photo of it (the paper
  background is removed automatically; optional AI clean-up), or reuse a saved one. Drag it on a live preview of the
  page, resize it from the corner or snap it to a corner, and choose this page, all pages, first, last or a range.
  With several images selected, the same position is applied to all of them in one click.
- **Organize PDF pages**: thumbnails you can drag to reorder, rotate left/right, delete, reverse — saved as a new PDF.
- **Make it PowerPoint-compatible**: any video → MP4 (H.264 + AAC, 1080p/720p/original), any audio → M4A or MP3.
- **Trim video / audio** from a start time to an end time, with frame previews. Exact mode (re-encode) or fast mode
  (no re-encoding, cuts at keyframes).
- **HEIC (iPhone) → JPG**, keeping colours and photo data. HEIC photos also work in every other image tool.
- **PDF → Word** (editable .docx, keeps tables and pictures; Arabic paragraphs are set right-to-left).
- **More accurate OCR** (PaddleOCR via ONNX Runtime) for photos and screenshots — English built in, Arabic as an
  ≈ 8 MB add-on — and **math formulas → LaTeX** (≈ 170 MB add-on). Each engine shows its pros and cons when you
  extract text and in Add-ons.

## v1.8.0 — Linux

- **New: Linux version** as a single AppImage (Ubuntu 22.04+, Debian 12+, Fedora, Mint…), built and
  smoke-tested on GitHub Actions next to the Mac and Windows builds.
- Right-click integration: Files/Nautilus (Scripts → Morphix), Nemo and Dolphin open the Action Hub with the
  selected files; Morphix also adds itself to the application menu and starts with the computer (XDG autostart).
- Global shortcut on Linux: X11 key grab (physical key, works with any keyboard layout, Caps/Num Lock safe);
  on Wayland a GNOME system shortcut runs `Morphix --hotkey`. With the shortcut, files copied with Ctrl + C in
  the file manager are used as the selection.
- New command line: `Morphix --hub FILE…` and `Morphix --hotkey` (forwarded to the running Morphix).
- The Action Hub gets a shape mask on X11 desktops without a compositor (no black corners).
- Interface words adapt on Linux (file manager, system tray, Super key) in Arabic and English.

## v1.7.2 — Dialog layout fix

- **Squeezed dialogs**: with the tall IBM Plex Sans Arabic font, some windows opened too short — drop-downs were
  squashed and the last lines of wrapped text were cut off (Speech → Text, Remove background, About, Compression).
  Every dialog now grows to the height its content really needs when it opens (never past the screen).

## v1.7.1 — Bug fixes

- **Windows · Office → PDF failed silently** (`Office conversion failed for <file>:` with an empty reason):
  LibreOffice was forced into the macOS/Linux-only "svp" display mode. No longer forced on Windows; Morphix waits
  through `soffice.com`; failures always include a reason.
- **Windows · slow presentation conversion** (≈ 1.5 min): uses Microsoft Office (PowerPoint / Word / Excel) for the
  PDF export when installed — invisible, never closes the user's open PowerPoint, falls back to LibreOffice.
  The LibreOffice profile is reused between conversions (locked; a parallel conversion uses a temporary one).
- **Studio sidebar**: the "Running in the background" card no longer overlaps or clips its text.
- **Mac build**: built outside iCloud with metadata cleared, so ad-hoc signing no longer fails.

## v1.7.0 — Background removal, documents & Excel tools

- **Add-ons** page (Studio, Settings and the M menu): every downloadable component with its size, a short
  description, install status, Download / Remove buttons and live progress.
- About: “Yousef A.Alghamdi” (Arabic: «من تطوير: يوسف الغامدي | Yousef A.Alghamdi»).

- **Remove background** for images (offline): ISNet “Standard” (default) and BiRefNet “Finest edges”
  (Macs with 16 GB+). The subject keeps its exact original pixels and full resolution (lossless PNG);
  transparent, white or black background. Model downloads once on first use.
- **Mixed documents** (Word + PowerPoint + Excel + images + PDF): “Merge everything into one PDF”
  (with order dialog) or “Convert each file to its own PDF”. Several Word/PowerPoint files can be merged too.
- **Excel tools**: PDF with each sheet fitted on one page, CSV per sheet (UTF-8, Arabic-safe),
  split sheets into files (formatting kept), merge workbooks (formatting, widths, merged cells, formulas),
  CSV → Excel (keeps leading zeros, right-to-left for Arabic data).
- Settings in Arabic: right-aligned sidebar with the symbol after the words; file-action list draws its own
  tick boxes (macOS showed only one in right-to-left lists).
- About page: centred design, “completely free” note, developer line centred in a smaller font.
- Morphix now starts with the computer by default (can be turned off in Settings → Startup).

## v1.6.0 — Action Hub, Arabic interface, stronger compression

- Settings preview is rendered as an image of the real hub, so tiles never overlap.
- Arabic: sliders fill from the right; check boxes / radio buttons sit at the right of their text.
- About: mission statement and “Developed by: Yousef bin Abdulaziz Alghamdi” with contact links.
- Speech → Text: “Maximum accuracy” (large-v3 at full precision, beam 8) and optional audio clean-up.
- Build_Morphix_Mac.command produces a standalone Morphix.dmg for users without Python
  (LibreOffice now optional; Finder permission text and menu-bar mode added to the bundle).

- **Quick Wheel → Action Hub**: shapes (wheel / square / rectangle / bar), screen position
  (pointer, center, top, bottom, left, right, remembered), and visibility (shortcut only / always on screen,
  refreshes the Finder selection on hover). Labels wrap instead of being cut.
- **Bilingual interface (Arabic / English)**: asked on first launch, changeable in Settings → Language
  (Morphix restarts itself). Arabic is a full right-to-left layout with natural, non-literal wording.
- **OCR** action in the hub for PDFs (makes scanned PDFs searchable).
- **PDF compression**: stronger image down-sampling and a new “Extreme” level that redraws pages as
  compressed images (110→55 DPI), plus a black-and-white option. The smallest valid result always wins.
- **Speech → Text accuracy**: new “Most accurate (large-v3)” model, Arabic/English style prompts, context
  carried across parts, tuned VAD and hallucination filters.
- Studio redesign: logo beside the name, *By Yousef*, tool buttons with icons, “Show in Finder” after a task.
- Fixed: a ⌘ shortcut recorded in Settings was saved as Ctrl on macOS (Qt swaps the keys) and never fired.
- Fixed: Studio tool list squashed its buttons instead of scrolling; “&” rendered as an underscore.
- macOS: Morphix asks for Accessibility permission itself and enables the shortcut as soon as it is granted.

## v1.5.0 — Offline Speech → Text + stability

### New
- **Speech → Text (Arabic / English, offline)** for audio *and* video files, from the Quick Wheel and Studio.
  Outputs TXT (paragraphs), TXT with timestamps, SRT and WebVTT.
- Built for long recordings (tested pipeline on a 5-hour file: flat ~160 MB memory):
  silence-aware ~10 min chunks, live partial transcript, checkpoint + automatic resume,
  live progress / time remaining, Cancel, keeps the Mac awake while running.
- Studio → **Speech models**: one-time model download (Fast ≈480 MB / Accurate ≈1.6 GB);
  afterwards the model always loads with `local_files_only=True`.
- More audio/video types recognised (m4b, opus, wma, amr, caf, mts, wmv, flv, …).
- `Morphix.app` launcher generated on first setup — daily use without Terminal.

### Fixed
- **Open Studio from the M menu crashed** (`NameError: sys` in quickwheel.py).
- Minimising Studio quit it (spontaneous hide event treated as close).
- "Start at login" used the old `.venv` (Anaconda) instead of `.venv_clean`.
- Launcher required Homebrew Python; now also accepts python.org Python and skips Anaconda.
- Launcher's old-instance detection could match its own grep; can now stop old helpers for you.
- Studio and Quick Wheel had two diverging copies of the conversion engine; `main.execute` now
  delegates to `engine_core`.
- Error dialogs show the actual message instead of a full Python traceback.
- Closing Studio / quitting during a task now offers to cancel instead of blocking.

## v1.4.11 — Background M menu / wheel input fixes

- Prevent QSystemTrayIcon macOS click Trigger from launching the wheel behind its native menu.
- Defer menu actions until after dismissal; macOS wheel is a focusable Window and explicitly activates.
- Nonblocking Finder selection with QProcess + timeout instead of blocking the GUI with osascript.
- Detect old background Morphix helpers from other extracted folders and prefer Homebrew .venv_clean.
- Add GUI wheel native click diagnostic.

## 1.4.5 — Ordered PDF + Image Merge

- Contextual wheel profile for PDF and image mixtures.
- Merge to PDF supports interleaved PDF / PNG / JPEG / other Pillow-supported raster images.
- Full multi-page PDFs remain intact in their exact sequence position.
- Before conversion, a drag-to-reorder dialog confirms the sequence in Wheel and Studio.
- Incremental selection highlights retain already selected order while the wheel is monitoring Finder.
- Compression safeguard prevents rewriter from choosing a smaller PDF when page images disappeared.
- Regression tests cover mixed ordering, multi-page documents, transparency and conversion subprocess.

## v1.1 — 2026-10-21

- Added compression levels and strength slider from wheel and Studio.
- Optional image resizing, first-image size preview, and PDF image-aware optimization.
- Added six new compression engine regression tests.

### v0.8.3
- Interactive start now always displays a welcome launcher; `--background` is opt-in.
- Added `--studio`, `--settings`, `--test-wheel`, and `--background` startup routes.
- Eliminated persistent welcome flag as a cause of no visible window.

## v0.8
- Settings redesigned with blue-glass sidebar layout, live wheel preview, color accents, size, opacity, edge-glow, animation speed and pointer-position controls.
- Real desktop Quick Wheel and preview share the same renderer.
- File Actions tab supports per-file-type reordering and visibility; Shortcuts and About tabs included.
- Settings are saved only on confirmation; Cancel discards the draft.
- Background menu-bar mode and Finder shortcut from v0.7 retained.
- Native OS backdrop blur, login launch, signed installers, and bundled Office engine remain future work.

# Morphix Changelog

## v0.7
- New original logo: M + file-conversion orbit, blue gradient.
- Logo replaces former diamond throughout Splash / About / menu-bar / app icon.
- Quiet startup: Studio stays hidden; menu-bar utility remains running until Quit.
- Smaller cursor-anchored Quick Wheel (290px default, 240–380px adjustable).
- Transparent glass-style blue ring, editable opacity and options.
- Global keyboard hotkey remains macOS AppKit main-thread registration.

# Morphix Changelog

## v0.5.1 — Branding + Contact
- Dark-blue translucent splash screen with short fade-in and italic `By Yousef`.
- About / Contact: clickable LinkedIn, Reddit, and Gmail links.
- Recolored main window accents in blue.
- No feedback form.
- Future: global Quick Wheel, macOS Finder and Windows Explorer integrations.

# Morphix changelog

## v0.5
- Added `visual_editor.py` with visual PDF page organizer and image crop editor.
- Integrated both into context-aware action list and Shift quick actions.
- Kept v0.4 conversion and batch-processing actions.
- Source compiles; GUI runtime and cross-platform packaging not yet verified.

## v0.6 preview — Finder/Explorer Quick Wheel

- Translucent dark-blue radial Quick Wheel drawn in Qt, context-aware shortcuts.
- macOS Finder selection retrieval through AppleScript, foreground Windows Explorer selection through pywin32.
- Global shortcut via pynput, editable in settings; macOS may require Accessibility and Automation permissions.
- Tray/menu-bar app remains running when Studio closes; Studio is available from the tray.
- Wheel Editor reorders/hides actions by file category, with a maximum of six visible sectors.
- Multi-page PDF → PNG/JPG produces Page_001.. images in one ZIP; single-page PDFs export a single image.
- Smart actions save beside inputs in one folder, or into ~/Documents/Morphix Output for files across folders.
- NOT yet a self-contained macOS/Windows installer; Office engine still not bundled.

## v0.6.1 — Fix macOS native shortcut crash
- Replaced macOS `pynput` listener with AppKit `NSEvent` monitoring registered on the main thread.
- Split keyboard dependencies by OS: PyObjC on macOS, pynput on Windows.
- Updated permissions documentation and added lightweight shortcut tests.
- Known limitation: not yet runtime-verified on a Mac with macOS 27.

## v1.4.6 — Studio redesign and shortcut recorder
- Modern batch Studio with sidebar, hero shortcut, file workspace, actionable tools and job activity.
- Native-style shortcut recorder: click and press keys; visible modifiers and keys; saved to QSettings.
- Stable key-position matching on Mac, plus Windows scan-code hook (device verification pending).
- Quiet menu-bar/tray startup, optional launch at login, conditional macOS Dock visibility.
- Source runtime/CLI unchanged; no new external runtime dependency required.

## v1.4.7 — Studio process isolation
- Isolated Studio window in normal separate Qt process, keeping background wheel as a stable accessory.
- Dismissed translucent always-on-top wheel before opening Studio.
- Removed process-global key event filter from Studio; Shift key is scoped to file list.
- IPC for navigation, selected files, wheel settings, and hotkey reloads.
- Added interactive macOS/Windows Qt click self-test.
