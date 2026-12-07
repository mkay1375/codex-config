---
name: demo-ui
description: Create a lightweight, interactive UI prototype for a new screen or redesign so the user can review it and use it as a reference for later implementation.
---

# Demo UI

## Browser previews

Open created pages, demos, and local apps in Codex's internal browser (`iab`) by default,
and keep interactive previews there. Use the available internal-browser tools; with
`cua_repl`, select `cua.createBrowserTab('iab', url, { visible: true })`. Headless
Playwright is appropriate for automated tests. Open a visible external browser only
when the user requests it or a demonstrated internal-browser limitation requires it;
explain the limitation when using that fallback.

Use the request after `$demo-ui` as the design brief. For example, `$demo-ui redesign admin page` means prototype the admin page for review. Treat a later request to implement the demo as a separate task.

1. If the screen exists, inspect its current UI, shared styles, and relevant flows. Use the user's references and the project's terminology. Make reasonable design assumptions and call out any that matter when sharing the demo.
2. Save an isolated, browser-openable prototype. Default to `demos/<screen-name>/index.html` in the workspace, with embedded CSS and JavaScript. Honor a requested location or an existing prototype convention. Use representative mock data and simulate the interactions and states needed to evaluate the design. Keep production files, services, and data untouched.
3. Open the prototype in the internal browser when browser tools are available. Check the layout at relevant viewport sizes and exercise the main interactions. Share a link to the saved demo and, when possible, screenshots of the key states. Include brief handoff notes for behavior or assumptions the demo cannot convey on its own.

When asked to implement a demo, use the referenced file or the unambiguous demo from the conversation. Carry its agreed layout, states, and interactions into the application's existing components and data flows.
