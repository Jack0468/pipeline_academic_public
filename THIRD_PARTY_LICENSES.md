# Third-party licences

`pipeline_academic` and the Study loop Obsidian plugin are licensed under the MIT License (see [LICENSE](LICENSE)). The repository does not vendor third-party packages; they are installed separately from their upstream registries.

## Dependencies

| Package | Used for | Licence | Required or optional |
|---|---|---|---|
| `pyyaml` | reading and writing YAML configuration and state files | MIT | Required (runtime) |
| `python-dotenv` | loading local settings from `.env` files | BSD-3-Clause | Required (runtime) |
| `openpyxl` | reading Excel results workbooks | MIT | Required (runtime) |
| `pypdf` | reading PDF slides, tutorials and past papers | BSD-3-Clause | Required (runtime) |
| `tzdata` | time-zone data for study plans and calendars | Apache-2.0 | Required (runtime) |
| `pymupdf` | printed handbook, notes sheet, book index, faster PDF reading, and test fixtures | GNU AGPL-3.0 (or commercial licence from Artifex) | Optional (`pdf` extra; also `dev` for test fixtures) |
| `google-genai` | calling the Gemini API (`api` backend) | Apache-2.0 | Optional (`ai` extra) |
| `google-api-python-client` | syncing study blocks with Google Calendar | Apache-2.0 | Optional (`google` extra) |
| `google-auth-oauthlib` | OAuth sign-in for Google Calendar | Apache-2.0 | Optional (`google` extra) |
| `beautifulsoup4` | parsing HTML from Canvas, unit outline and degree-rules pages | MIT | Optional (`canvas` extra; also `dev`) |
| `pytest` | running the Python test suite | MIT | Optional (`dev` extra) |
| `ruff` | Python linting and formatting checks | MIT | Optional (`dev` extra) |
| `esbuild` | bundling the Study loop Obsidian plugin (`main.js`) | MIT | Optional (plugin build) |
| `obsidian` | Obsidian API package for building the Study loop plugin | MIT | Optional (plugin build) |

## PyMuPDF and the GNU AGPL-3.0

Unlike the rest of the dependencies, `pymupdf` is dual-licensed by Artifex Software under the GNU AGPL-3.0 or a paid commercial licence.

- **If you install the `pdf` extra for your own study:** running it locally on your own machine does not require you to publish your notes or private files. The AGPL's sharing requirements apply when you distribute software that includes PyMuPDF or offer it over a network.
- **If you redistribute a bundle that includes PyMuPDF:** distributing a combined package, installer or application containing `pymupdf` triggers the GNU AGPL-3.0, which requires releasing the full corresponding source code of the combined work under AGPL-3.0 unless you hold a commercial licence from Artifex.
- **If you run the pipeline as a network service:** under section 13 of the GNU AGPL-3.0, running a hosted service over a network that uses `pymupdf` requires offering users the corresponding source code of that service under AGPL-3.0 unless you hold a commercial licence from Artifex.
- **The core works without it:** `pymupdf` is only needed for the printed handbook, notes sheet, book index and faster PDF reading. Every other part of `pipeline_academic` works without `pymupdf` using `pypdf` (BSD-3-Clause).
- **Alternatives:** leave the `pdf` extra uninstalled if you do not want AGPL obligations in a distribution or hosted service, or purchase a commercial licence for PyMuPDF from Artifex Software.

## External programs

Some optional tools invoke `pandoc` (GPL-2.0-or-later) and a LaTeX engine such as `xelatex` (LPPL and other open-source licences) if installed on your machine; they are called as separate external programs, not linked or bundled with `pipeline_academic`.

Last checked: 2026-12-06 from the installed package metadata.
