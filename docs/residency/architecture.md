# R00: architecture and compatibility record

Baseline: `d6e5ab1bead458d9af37636d2e81782bf4314276`. The checked tree contains `src/phimemory9`, setuptools package discovery, a static/local React/Vite lab, historic research branches and three existing CI workflows. There were no open pull requests during inspection. Additive paths avoid existing memory modules, tests, databases, and workflow execution assumptions.

## Decision 01: two memory domains

Existing informational memory owns provenance, nested blobs, persistent Living Memory continuity and governed mutation plans. The substrate in `core.py` and `living_store.py`, frozen cross-language vectors, and `governance.py` inform test and receipt design but are not changed or migrated. ΦResidency models machine resource identity, residency and activity. Its event storage and preservation records never open an informational-memory store. No new dependency is needed for the Python core.

## Decision 02: observe before reclaim

The [Chrome Tabs reference](https://developer.chrome.com/docs/extensions/reference/api/tabs) distinguishes tab metadata from privileged URLs, titles and page content. Default observation uses no host/content URLs or tab title persistence. Exact tab working set, shared renderer assignment, background jobs, unsaved forms and unsupported dependencies are unknown, not zero. Discard is a lifecycle transition, not a JavaScript heap checkpoint. Conflicting protection, visibility, active media, downloads, stale observations and missing capability evidence prevent automatic reclamation. An advisory may state why a tab is withheld. The extension starts in OBSERVE, has no ambient host access, and makes no network requests.

## Decision 03: telemetry makes no claims about intent

[Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) uses local framed stdio behind explicit user registration and an exact allowed extension origin. Prefer Python stdlib for this repository's optional companion unless a separately pinned native toolchain is justified. [Win32 GetPerformanceInfo](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo) reports physical/page/commit data; [PROCESS_MEMORY_COUNTERS_EX](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex) distinguishes working set and private commitment, not per-tab memory or residency for shared GPUs. No remote listener, process control, handle escalation or automatic runtime install.

## Data labels and authority matrix

| Surface | Inputs | External authority | At R00 |
| --- | --- | --- | --- |
| Informational memory | Existing records | Existing held governance only | Unchanged |
| Synthetic residency | Authored fixture IDs | None | Planned |
| Browser observation | Coarse local tab state | None outside operator profile | Planned |
| Browser adaptive | Exact per-operation consent, fresh cooperative observations | Held until independent gate | Not enabled |
| Windows companion | Limited read-only operator requests | No install, no writes, no network | Planned |
| Peers | Public repository evidence and offline fixtures | No writes or live dispatch | Pins only |

Threat model: malicious web pages, untrusted extension messages, process identity reuse, undefined stale telemetry, concurrent events, tab-ID reuse, corrupt records, replay, overbudget counts, shared attribution and privacy leakage. Unauthenticated state changes and hidden navigation are out of scope. Live installations and data collection on WaveLab are out of scope. A later test must distinguish native Chrome, generic Chromium and physical WaveLab observations.

## Baseline check

Clean checkout Python 3.12.16: **225 discovered, 224 passed, 1 skipped**. Node 24.24.0 frozen vectors and existing React build are rerun with every applicable patch. Existing hosted tests are kept as-is. [Public peer pins](peer-sources.json) establish only reference provenance.
