# Cover Letter Generator

Create PDF cover letters and motivation letters from plain text. Keep your contact details in one local profile and write each application in a separate file. The generator formats the address, date, subject, greeting and closing in English, French, Portuguese, Spanish, German or Italian.

This fork of [Gabriel Vérité’s CV Generator](https://github.com/In-Veritas/cv-generator) adds a letter generator and reuses the bundled contact icons. The original CV app is still available. See the [CV instructions](README-CV.md).

## Quick start

Use Python 3.10 or later. Install the static Noto Sans font files (`NotoSans-Regular.ttf`, `NotoSans-Bold.ttf`, `NotoSans-Italic.ttf` and `NotoSans-BoldItalic.ttf`). The generator looks in `/usr/share/fonts/noto` by default. If your files are elsewhere, set `NOTO_FONT_DIR` to their directory.

Run these commands from the repository root on Linux or macOS.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# On Debian or Ubuntu with fonts-noto-core installed, uncomment the next line.
# export NOTO_FONT_DIR=/usr/share/fonts/truetype/noto
.venv/bin/python build_letter.py --profile profile.example.json examples/*.txt
```

Open the PDFs in `out/` to see the English and French examples.

## Write a letter

Copy the profile once and edit it to add your name, location and contacts. You can use a single string for each title and subtitle or provide translations as shown in the example.

```sh
cp -n profile.example.json profile.json
mkdir -p letters
.venv/bin/python build_letter.py --new en letters/application.txt
```

Edit `letters/application.txt`, then build your PDF.

```sh
.venv/bin/python build_letter.py letters/application.txt
```

Use `-o out/application.pdf` to choose a filename for one letter. Pass several files or `letters/*.txt` to build a batch. Letters with the same output name overwrite one another, so give each application to the same company a distinct `output` field.

Git ignores `profile.json`, `letters/`, `out/` and local signature files named `signature*` at the repository root. Keep personal information in these locations. Files in `examples/` are public.

## Letter format

Each file starts with header fields. Put `---` on its own line before the body.

```text
lang: en
kind: cover
company: Example Systems
position: Software Engineer
enclosure: CV
---
I am applying for the {position} position at {company}.
```

Separate paragraphs with blank lines. Start bullets with `- ` and comments with `#`. Use `**bold**` and `__italic__` for emphasis. The generator substitutes header values in the body. See the [English](examples/example-en.txt) and [French](examples/example-fr.txt) examples.

| Header | Purpose |
| --- | --- |
| `lang` | Choose `en`, `fr`, `pt`, `es`, `de` or `it`. Defaults to English. |
| `kind` | Use `cover` for jobs or `motivation` for academic applications. |
| `company`, `position`, `ref` | Identify the employer, job and optional reference. |
| `program` | Supply a programme name in place of a job title. |
| `to_name`, `to_honorific`, `to_surname` | Add a recipient and optional `ms` or `mr` honorific. Omit these for a neutral greeting. |
| `to_role`, `department`, `address` | Separate address lines with `\|` or repeat the field. |
| `date`, `city` | Override the current date (YYYY-MM-DD) and profile city. |
| `enclosure` | Name an attachment such as a CV. |
| `subject`, `greeting`, `closing` | Override the generated wording. Use `subject: none` to omit the subject. |
| `title`, `subtitle` | Override the profile for a single letter. |
| `show_kind: no` | Hide the letter type label. |
| `output` | Set a filename inside `out/`. |

To add a signature, set `"signature": "signature.png"` in your local profile and put the image next to the script. To customise language defaults, edit `i18n.json`.

The generator reduces the text size down to 88% if needed to fit one page. Longer letters use the full text size across multiple pages.
