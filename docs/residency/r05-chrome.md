# R05 · Local Chrome extension

Manifest V3 starts in OBSERVE. ADVISORY makes review-only recommendations from coarse tab state and shows why it cannot recommend a normal page with incomplete dependencies. No tab is discarded, closed, navigated or reloaded by the shipped worker. Synthetic test-only discard is an injected observer fixture, not an authorization path or evidence of tab state preservation.

Optional `tabs` lets the operator add local domain exclusions; it is not present by default. No host permissions, content scripts, debugging, remote fetches, cookies, titles, form reads or saved full URLs. The file only projects a coarse scope classification. Optional native messaging is reserved for later separately installed telemetry. Tab ID protection and recent browser discard-state events live in session storage. Chrome may independently discard/restore a tab. Report that as a browser event, not an action by this extension or verified restoration.

Load unpacked on a clean disposable Chromium profile only when explicitly authorized. Use OBSERVE first, then ADVISORY. The emergency switch makes future mode output OBSERVE regardless of local settings. Removal via Extensions → Remove clears extension data; no native registration exists at this rung. Window/tab metadata is not renderer ownership or exact RAM.

The full Chrome package could not open its disposable singleton socket in the local execution sandbox. That failed launch is not product evidence. The exact pinned Chrome for Testing byte archive is checked and exercised in the authorized isolated Ubuntu CI job instead.
