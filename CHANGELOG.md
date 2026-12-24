## v1.15.0 — fixes from a full review of every tool

- Fixed: "square" QR codes saved as SVG could not be scanned (empty corner centres).
- Fixed: compressing could return a file bigger than the original; the original is kept now.
- Fixed: one damaged file stopped a whole batch; damaged files are skipped and listed, with plain messages (English and Arabic).
- Fixed: Crop PDF only hid the cut-off part; it is removed from the file now (text, pictures, small drawings; rotated pages too).
- Fixed: RAR was listed in Studio although it needs a licensed RAR program; it is hidden there when unavailable.

## v1.14.0 — trim your way, no more freezing, a new logo

- **Trim video and audio with real options.** *Keep the selected part*, *Remove the selected part* (the rest is joined,
  perfect for cutting out a mistake in the middle) or *Split into equal pieces* (30 s, 1 min, 5 min, 10 min or any length).
  Start and end have sliders, a time box, ±1 second buttons and a *Whole clip* button, with a picture of the first and
  last frame and the length you keep. Removing and splitting re-encode so every cut is exact; *Fast* (no re-encoding) is
  offered for *keep* and now says plainly that it cuts at the nearest keyframe.
- **The window no longer freezes.** Opening **Add-ons** imported the whole speech engine on the interface thread (several
  seconds on Windows, shown as "Not responding"); it is now a quick check. Reading a video's length, making preview
  pictures, thumbnails of videos arriving from the phone, the length shown in the speech window and reading the File
  Explorer selection for the Action Hub all run in the background. If the window ever stops answering for 5 seconds, the
  exact call is written to the log (`%LOCALAPPDATA%\Morphix\logs` on Windows).
- **New logo** — navy tile with a light-blue M and two pale bars — in the app, the installers and the Store tiles.
- Every tool was run again on real files (PDF, images, Office/Excel, video, audio, OCR, scanner, QR) and passes.

## v1.13.0 — a better scanner: live camera, pictures for every look, mark up and crop

- **Take photos with the computer's camera.** *Scan documents → Take photos* shows the live picture with the sheet's
  outline drawn on it (green when found) and an *in focus* hint. When the sheet stays still and sharp for about a second
  the page is taken by itself, then the camera waits until you move or change the page — so you can shoot a whole
  document one page after another. The shutter button takes a page by hand; *Delete last* undoes it; *Other camera*
  switches camera. Each shot is saved full size together with the corners that were found, so the page opens already
  straightened. Works with the built-in or a USB camera (OpenCV; no extra libraries in the app).
- **Choose a look by eye.** Every look is now a small picture of your own page.
- **Mark up & crop.** New tab with a pen (six colours, any thickness), a highlighter that keeps the writing readable,
  an eraser that paints white (hide a name, a number or a stain) and a crop rectangle; undo, clear marks and reset crop.
  Marks look the same in the preview and in the saved file at any quality.
- **More page tools.** Mirror left–right and top–bottom, *Copy page*, and *Retake* a page with the camera.
- **Many photos → one PDF.** Drop pictures on the window, add several at once or shoot them; the Save button says
  what you get (*Save as PDF · 5*) and the footer shows *5 pages → one PDF*.
- Arabic and English for every new text; the camera is mentioned in the privacy notes, and macOS / Microsoft Store builds
  declare the camera permission.

