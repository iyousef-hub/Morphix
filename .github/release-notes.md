## Morphix 1.12.0 — EPUB books, much more accurate OCR, a better scanner

### Download
| System | File |
|---|---|
| **macOS — Apple Silicon (M1–M5)** | `Morphix_macOS_1.12.0.dmg` — open it and drag Morphix into Applications. First time: right-click Morphix → **Open**. On macOS 15 or later, if it says "Not Opened", go to **System Settings → Privacy & Security** and click **Open Anyway**. |
| **macOS — Intel** | `Morphix_macOS_Intel_1.12.0.dmg` — same steps. |
| **Windows (x64)** | `Morphix_Windows_1.12.0.zip` — unzip it and run `Morphix.exe` (keep it together with the `_internal` folder). |
| **Linux (x86_64)** | `Morphix-1.12.0-x86_64.AppImage` — make it executable (`chmod +x`) and run it. |

### New
- **EPUB books (Kindle, Apple Books, Kobo).** Select a PDF and choose **To EPUB**: you get a book that reflows to any screen and font size, with a cover, a table of contents and the pictures. Choose *fixed pages* instead to keep every page exactly as it looks. Select **several images or PDFs** and **Make EPUB** puts them, in the order you choose, into **one** book (turn on text recognition and a scanned book becomes real, searchable text). Select an **.epub** file and choose **EPUB → PDF** to read it anywhere, with the book's contents kept as PDF bookmarks.
- **Arabic, English and the popular languages.** The language is detected automatically (Arabic, Persian, Urdu, Hebrew, English, French, Spanish, German, Italian, Portuguese, Turkish, Russian, Ukrainian, Dutch, Polish, Indonesian, Hindi, Bengali, Chinese, Japanese, Korean, Thai, Greek) or you pick it. Right-to-left books open from the right, and a quotation in the other direction inside a paragraph reads correctly.
- **Scanner: more tools.** Three new looks (Magic colour, Soft black & white, Pencil & light ink); **brightness, contrast, sharpness and a fine straighten slider** for every page; **straighten the text automatically**; **trim empty margins**; page sizes A5 and Legal with a margin choice; and **save the recognized text as a text file**.

### Better
- **OCR (images and PDFs) is much more accurate for Arabic and English.** Arabic lines used to come out with the words in reverse order; this is fixed. Photos are now straightened, cleaned of shadows and noise, and resized before reading; lines the reader used to skip are read one by one; mixed Arabic + English lines keep numbers, names and links in the right place. In our test pages the error dropped from about 69% to under 10% on photos, and clean pages are read at 98–100%.
- **Searchable PDF** now writes its hidden text in the correct order, so searching for an Arabic word finds it.
- **Scanner edge finding** works when the paper and the table are almost the same colour (white paper on a white or light desk), and is still exact on dark tables and in strong shadows. Black & white is sharper (about 6% better text recognition).

> These builds are not digitally signed. Windows may show a SmartScreen warning (**More info → Run anyway**).
