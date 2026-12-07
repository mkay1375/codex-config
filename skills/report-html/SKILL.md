---
name: report-html
description: Create or revise a report as a single self-contained HTML file that opens offline. Use for narrative reports, research findings, comparisons, and technical or analytical results delivered as portable HTML; use readable-html for paginated books and manuscripts.
---

# Report HTML

## Browser previews

Open created pages, demos, and local apps in Codex's internal browser (`iab`) by default,
and keep interactive previews there. Use the available internal-browser tools; with
`cua_repl`, select `cua.createBrowserTab('iab', url, { visible: true })`. Headless
Playwright is appropriate for automated tests. Open a visible external browser only
when the user requests it or a demonstrated internal-browser limitation requires it;
explain the limitation when using that fallback.

Render the requested result in one portable `.html` file. The report itself is the deliverable: a reader can open it directly without a server, installation, account, or network connection. Adapt its structure and visual design to the subject and audience rather than imposing a fixed template.

## Shape the report

- Use the user's supplied material and the evidence gathered for the task. Preserve requested scope and language; distinguish established findings, interpretation, assumptions, and missing evidence. Do not invent figures or citations to fill a layout.
- Lead with the main result and its implications. Include supporting detail, comparisons, methodology, limitations, and source references where they help readers assess the result. Add a table of contents when length warrants it.
- For quantitative material, keep units, periods, denominators, and definitions visible. Label chart axes and provide readable values or a table where needed; explain derived calculations. Choose charts only when they clarify the finding.
- Follow applicable UI and language preferences. Use semantic headings, comfortable line lengths, responsive layouts, and accessible contrast. Support light and dark appearance with System as the default. Set `lang` and direction explicitly; handle mixed RTL/LTR text and code correctly.

## Make the file self-contained

- Embed all required CSS, JavaScript, report data, images, icons, and custom fonts inside the HTML. Prefer inline SVG for diagrams and modest charts, and data URLs for binary assets. System fonts need no embedding; include licenses for embedded assets when required. For Persian, prefer an available, appropriately licensed embedded Vazirmatn font with a sans-serif fallback.
- Do not depend on CDNs, remote fonts, external stylesheets or scripts, sibling files, absolute filesystem paths, runtime fetches, imports, or a build/server step to view the result. If a visualization library is necessary, bundle it inline with its license. Keep meaningful report content readable when JavaScript is unavailable.
- Source citations may link to external pages, but report text, tables, and charts must remain usable offline. Make outbound actions explicit and user initiated; do not add analytics, automatic requests, or publication as part of delivery.
- Treat supplied content as data. Escape text and attribute values before inserting them into HTML; sanitize any intentionally supported source HTML. If embedding JSON in a script element, use a real serializer and escape `<` as `\u003c` so source text containing `</script>` cannot end the element. Populate text with `textContent` rather than `innerHTML`.
- Add interactivity only when it helps the reader, such as section navigation, table filters, or chart detail. Use keyboard-accessible controls with labels. Explain empty filter states. If saving preferences locally, tolerate storage being unavailable for `file://` documents.
- Include print styles that retain the report's content, expand collapsed evidence, hide navigation controls, and keep tables and charts legible on paper.

## Verify and deliver

Save to the user's chosen path, or a descriptive `.html` filename in the current task's output directory. Keep temporary data and build files outside the deliverable folder unless requested.

Open the final file in the internal browser when available and inspect desktop and narrow mobile layouts, light and dark appearance, navigation, and any interactive controls. Verify offline operation with networking blocked or disconnected, including fonts and charts. Check for clipped content, console errors, missing assets, and unintended resource requests. Inspect print output when available. If browser verification is unavailable, inspect resource references and content statically and disclose that visual/runtime checks were not run.

Return a clickable link to the final HTML and a brief statement of the main result. Include a preview screenshot when available and disclose material evidence or verification limitations. Do not require hosting or publish the report unless requested.
