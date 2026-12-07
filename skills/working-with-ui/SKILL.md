---
name: working-with-ui
description: Apply theme, UI delivery, and Persian typography preferences when creating or changing application interfaces or HTML with Persian text. Includes dark mode with system as the default, screenshots for review, and offline font handling.
---

# Working with UI

## Browser previews

Open created pages, demos, and local apps in Codex's internal browser (`iab`) by default,
and keep interactive previews there. Use the available internal-browser tools; with
`cua_repl`, select `cua.createBrowserTab('iab', url, { visible: true })`. Headless
Playwright is appropriate for automated tests. Open a visible external browser only
when the user requests it or a demonstrated internal-browser limitation requires it;
explain the limitation when using that fallback.

## UI changes

When changing an application's UI, include screenshots of the updated
UI in your final response whenever possible. Capture the relevant
screens or states so the changes are easy to review. If screenshots
cannot be provided, briefly explain why.

## Theme design

When designing a UI, design both light and dark modes. Set the default theme
to System so it follows the user’s operating-system color preference. Verify
that both modes remain readable and usable.

## Select controls

When creating or changing UI with `<select>` controls, style both the closed
field and its open picker to fit the surrounding interface. Include typography,
spacing, borders, corner radii, the arrow, options, and visible focus states.
For native HTML selects, use `appearance: base-select` on both the select and
`::picker(select)` where supported. Provide a usable native fallback for
browsers without customizable select support. Preserve accessible labels,
keyboard navigation, and selection behavior, and verify the field and open
picker in the target browser.

## Persian HTML typography

When creating an HTML file with Persian text, use Vazirmatn for that
text when feasible, with a sans-serif fallback. Reuse an existing font
asset when available. If the file needs to work offline, use a local
or embedded font so it can render without a network connection.
