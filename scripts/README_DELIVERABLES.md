# Review II artifact authoring

The final editable files are in `deliverables/`. The presentation contains 22 slides, 22 sets of speaker notes, 6 native tables, 1 native chart with an embedded XLSX data snapshot and 1 native Office Math equation. The architecture consists of editable shapes and connectors. The report contains 14 pages and 2 native Word equations.

The authoring environment uses the bundled Codex runtime:

- Node: `/Users/harik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node`
- Python: `/Users/harik/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3`
- Packages: `/Users/harik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules`
- LibreOffice: `/Users/harik/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice`

The app itself does not need these authoring tools. See the root README to run the app.

Authoring sources:

1. `scripts/prepare_deliverable_results.py` reads the measured evaluation summary and prepares slide/report results.
2. `artifacts/build/build_deck.mjs` uses first-party Artifact Tool to create the editable presentation and slide PNGs.
3. `scripts/patch_pptx_equation.py` inserts a native DrawingML Office Math equation, following Microsoft MS-ODRAWXML 3.5: https://learn.microsoft.com/en-us/openspecs/office_standards/ms-odrawxml/38b13e1f-1102-4bb7-819a-dd5d9abdb176
4. `artifacts/build/finalize_deck.mjs` checks the PowerPoint package, native tables/chart, embedded workbook, fonts, geometry and re-import. Use a new final filename and receipt path for a new revision.
5. `scripts/build_report.py` creates the DOCX with python-docx and native OMML equations.

Every final slide and document page was rendered and visually inspected. The PPTX was rendered by both Artifact Tool and bundled LibreOffice. Structural validation reports reside under `artifacts/build/`. Native Microsoft PowerPoint opening/editing was not separately tested. The final stable PPTX is byte-identical to the validated version recorded in `presentation-validation-v6.json`.

When changing result values, rerun the experiment first, rebuild the content, then re-render and inspect all affected pages/slides. Do not update values only in screenshots. The report embeds the complete 1600×900 local dashboard screenshot at its original aspect ratio. The slide uses a native crop of that same screenshot.
