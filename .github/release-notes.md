## Morphix 1.15.0 — fixes from a full review of every tool

### Download
| System | File |
|---|---|
| **macOS — Apple Silicon (M1–M5)** | `Morphix_macOS_1.15.0.dmg` — open it and drag Morphix into Applications. First time: right-click Morphix → **Open**. On macOS 15 or later, if it says "Not Opened", go to **System Settings → Privacy & Security** and click **Open Anyway**. The first time you use the camera, allow it when macOS asks. |
| **macOS — Intel** | `Morphix_macOS_Intel_1.15.0.dmg` — same steps. |
| **Windows (x64)** | `Morphix_Windows_1.15.0.zip` — unzip it and run `Morphix.exe` (keep it together with the `_internal` folder). |
| **Linux (x86_64)** | `Morphix-1.15.0-x86_64.AppImage` — make it executable (`chmod +x`) and run it. |

### Fixed
- **QR codes saved as SVG in the "square" style could not be scanned.** The three corner squares were drawn with an empty centre. They are drawn correctly now (PNG and PDF were fine).
- **Compressing could make a video or audio file bigger.** If a file is already compressed as far as it goes and re-encoding would grow it, Morphix now keeps the original and says so.
- **One damaged file no longer stops the whole batch.** Pictures, PDFs, videos, audio and Office files are processed one by one; a damaged file is skipped and the result lists which ones were skipped. If every file is damaged you get a plain sentence (in Arabic too) instead of a technical error.
- **Crop PDF now really cuts.** Before, the cut-off part was only hidden and could still be copied out of the file. Now text, pictures and small drawings outside the crop are removed from the file (also for rotated pages and in the visual editor).
- **RAR is no longer offered in Studio when it cannot work.** It needs a separately licensed RAR program; on the Action Hub it stays greyed out with the reason. ZIP and TAR.GZ are unchanged.

### Under the hood
- New automatic tests for each of these fixes (224 tests pass).
- `README` and the Arabic start guide show the right version.

### Checked
All tools were run again on real files (PDF, pictures, HEIC, Office/Excel, video and audio, trim, compress, OCR Arabic + English, searchable PDF, scanner, speech to text, background removal, QR, phone transfer).

> These builds are not digitally signed. Windows may show a SmartScreen warning (**More info → Run anyway**).
