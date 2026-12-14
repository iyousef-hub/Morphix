## Morphix 1.14.0 — trim your way, no more freezing, a new logo

### Download
| System | File |
|---|---|
| **macOS — Apple Silicon (M1–M5)** | `Morphix_macOS_1.14.0.dmg` — open it and drag Morphix into Applications. First time: right-click Morphix → **Open**. On macOS 15 or later, if it says "Not Opened", go to **System Settings → Privacy & Security** and click **Open Anyway**. The first time you use the camera, allow it when macOS asks. |
| **macOS — Intel** | `Morphix_macOS_Intel_1.14.0.dmg` — same steps. |
| **Windows (x64)** | `Morphix_Windows_1.14.0.zip` — unzip it and run `Morphix.exe` (keep it together with the `_internal` folder). |
| **Linux (x86_64)** | `Morphix-1.14.0-x86_64.AppImage` — make it executable (`chmod +x`) and run it. |

### New
- **Trim video and audio with real options.** Choose **Keep the selected part**, **Remove the selected part** (the rest is joined — cut a mistake out of the middle) or **Split into equal pieces** (30 s, 1 min, 5 min, 10 min or any length). Sliders, a time box, ±1 second buttons, **Whole clip**, and a picture of the first and last frame show exactly what you keep.
- **New logo** — a navy tile with a light-blue M and two pale bars — in the app, installers and Store tiles.

### Fixed
- **"Not responding" on Windows.** Opening **Add-ons** loaded the whole speech engine on the window's own thread; it is now an instant check. Reading a video's length, preview pictures, video thumbnails from the phone, the length in the speech window and reading the File Explorer selection all run in the background now.
- If the window ever stops answering for 5 seconds, the exact call is written to the log (`%LOCALAPPDATA%\Morphix\logs` on Windows) so it can be fixed fast.
- **Fast trim** says plainly that it cuts at the nearest keyframe (use **Exact** for a precise cut).

### Checked
Every tool was run again on real files — PDF (merge, split, compress, crop, rotate, organize, text, OCR, searchable PDF, → Word, images), pictures (convert, compress, resize, HEIC, background removal), Excel/Office → PDF, video and audio (convert, join, trim, compress, PowerPoint-ready), scanner, QR — and all pass.

> These builds are not digitally signed. Windows may show a SmartScreen warning (**More info → Run anyway**).
