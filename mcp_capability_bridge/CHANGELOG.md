# Changelog

## 1.1.34

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r1` → `3.54.1-r2`

## 1.1.33

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `glib` `2.88.4-r0` → `2.88.4-r1`

## 1.1.32

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `cups-libs` `2.4.19-r1` → `2.4.21-r0`

## 1.1.31

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r0` → `3.54.1-r1`

## 1.1.30

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `dbus-libs` `1.16.2-r2` → `1.16.6-r0`

## 1.1.29

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.8.2-r0` → `3.8.3-r0`
  - `pyc` `3.14.10-r2` → `3.14.11-r0`
  - `python3` `3.14.10-r2` → `3.14.11-r0`
  - `python3-ndbm` `3.14.10-r3` → `3.14.11-r0`
  - `python3-pyc` `3.14.10-r2` → `3.14.11-r0`
  - `python3-pycache-pyc0` `3.14.10-r2` → `3.14.11-r0`

## 1.1.28

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libseccomp` `2.6.1-r0` → `2.6.2-r0`
  - `sqlite-libs` `3.53.4-r0` → `3.54.1-r0`

## 1.1.27

- Stop pinning Chromium and ChromeDriver to an exact Alpine version. Alpine
  only publishes the latest Chromium build, so each Chromium security update
  removed the pinned version and blocked the image build. The App now installs
  the current Chromium (158.0.8127.107-r0 today); later updates arrive through
  the daily base refresh, which runs the browser tests before releasing them.

## 1.1.26

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `ffmpeg-libavcodec` `8.1.3-r0` → `8.1.4-r0`
  - `ffmpeg-libavformat` `8.1.3-r0` → `8.1.4-r0`
  - `ffmpeg-libavutil` `8.1.3-r0` → `8.1.4-r0`
  - `ffmpeg-libswresample` `8.1.3-r0` → `8.1.4-r0`

## 1.1.25

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.8.1-r0` → `3.8.2-r0`

## 1.1.24

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `krb5-libs` `1.22.2-r1` → `1.22.3-r0`
  - `libcrypto3` `3.5.9-r0` → `3.5.9-r1`
  - `libexpat` `2.10.0-r0` → `2.11.0-r0`
  - `libssl3` `3.5.9-r0` → `3.5.9-r1`
  - `libxml2` `2.13.9-r2` → `2.13.9-r3`
  - `zlib` `1.3.2-r1` → `1.4-r0`
  - `zstd-libs` `1.5.7-r2` → `1.6.0-r1`

## 1.1.23

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.5.2-r1` → `3.8.1-r0`
  - `pyc` `3.14.10-r1` → `3.14.10-r2`
  - `python3` `3.14.10-r1` → `3.14.10-r2`
  - `python3-ndbm` added (`3.14.10-r3`)
  - `python3-pyc` `3.14.10-r1` → `3.14.10-r2`
  - `python3-pycache-pyc0` `3.14.10-r1` → `3.14.10-r2`

## 1.1.22

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `glib` `2.88.1-r1` → `2.88.4-r0`

## 1.1.21

- Update the pinned Alpine Chromium and ChromeDriver packages to
  158.0.8127.36-r0; 156.0.8078.79-r0 is no longer published.

## 1.1.20

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libfontenc` `1.1.9-r0` → `1.1.10-r0`

## 1.1.19

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `gnutls` `3.8.13-r0` → `3.8.14-r0`

## 1.1.18

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `mbedtls3` `3.6.7-r0` → `3.6.8-r0`

## 1.1.17

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `nss` `3.124-r0` → `3.133-r0`

## 1.1.16

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libxslt` `1.1.43-r3` → `1.1.43-r4`

## 1.1.15

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libopenmpt` `0.8.9-r0` → `0.8.10-r0`

## 1.1.14

- Update `mcp` from 1.28.1 to 1.30.0 to fix GHSA-w4fh-qvv9-3v23, GHSA-5h93-6whr-6q8j,
  GHSA-rwrf-2pqf-9j8j and GHSA-84m7-p3x7-pcfv.

## 1.1.13

- Update the pinned Alpine Chromium and ChromeDriver packages to
  156.0.8078.79-r0; 155.0.8059.84-r0 is no longer published.

## 1.1.12

- Follow the current Home Assistant base image (s6-overlay 3.2.3.2, s6 2.15.1.0,
  s6-rc 0.7.0.0, s6-linux-init 1.2.0.2, execline 2.9.9.2): the AppArmor profile
  now matches the versioned s6 package directories by version pattern while
  keeping every executable name exact, so a routine base update no longer
  breaks startup.
- Read the s6 `user` and `user2` bundles from `/etc/s6-overlay/user-bundles.d`,
  where s6-overlay 3.2.3.2 now defines them, instead of the deprecated
  `/etc/s6-overlay/s6-rc.d` location.
- Update the pinned Alpine Chromium and ChromeDriver packages to
  155.0.8059.84-r0; 151.0.7922.173-r0 is no longer published.

## 1.1.11

- Load an external `/ssl` private key into the TLS context during the privileged
  bootstrap, then permanently drop to UID/GID 1000 before constructing either
  application surface. The key is never copied or exposed to the runtime user.

## 1.1.10

- Stage external TLS keys under ephemeral `/run` so HAOS capability dropping
  cannot block the privileged-to-unprivileged handoff.

## 1.1.9

- Securely stage administrator-provided private keys from `/ssl` into the
  unprivileged runtime with mode `0600` instead of requiring broad read access.

## 1.1.8

- Enable Chromium's Network domain before reading a pinned Web target
  certificate and log certificate-unavailable refusals safely.

## 1.1.7

- Add optional SHA-256 certificate pinning for outbound HTTPS Web targets.
- Verify the certificate used by Chromium before installing Basic credentials
  or filling form credentials, with precise bilingual errors and safe logs.

## 1.1.6

- Keep CSRF protection functional when Home Assistant Ingress is opened over
  HTTP, while retaining Secure cookies for browser-facing HTTPS Ingress.

## 1.1.5

- Restrict the Home Assistant App and CI image builds to AMD64 only.

## 1.1.4

- Harmonize the neutral certificate-regeneration button with Agent Execution Plane.

## 1.1.3

- Report a degraded service when an invalid certificate prevents the public
  MCP listener from starting.
- Show listener state on Transport & TLS and confirm neutral certificate
  regeneration with an explicit fingerprint-change warning.

## 1.1.2

- Enrich the Overview with live configuration and runtime metrics.
- Normalize version headings so Home Assistant can isolate the current release
  notes instead of displaying the complete changelog.

## 1.1.1

- Move MCP server-certificate controls to a dedicated Transport & TLS page.
- Correct translated Home Assistant network descriptions.

## 1.1.0

- Default the MCP listener to HTTPS with persistent self-generated or external
  certificates, fingerprint visibility and explicit regeneration.
- Preserve optional HTTP interoperability with an unencrypted-transport warning
  while keeping Ingress administration independent of public TLS validity.

## 1.0.1

- Expand the French and English guides with detailed namespace, SSH target,
  JSON token-template/schema, Web-session, ACP/AEP integration, security, and
  troubleshooting examples.
- Refresh the exact matching Alpine Chromium and ChromeDriver package revision
  required by the current HAOS base repository.

## 1.0.0

- Promote the Home Assistant App metadata to stable after complete real-HAOS
  Lot 4 acceptance of startup, UI, persistence, repeated MCP calls, Web-session
  cleanup, cold backup/restore, runtime resilience and AppArmor confinement.
- Declare SQLite generation 1 as the production-data compatibility cutoff.
- Preserve the complete 0.7.0 runtime and protocol behavior unchanged.

## 0.7.0

- Prepare the Lot 4 production candidate with fail-fast global, namespace,
  adapter and target capacity limits; the Bridge never builds an implicit
  in-memory execution queue.
- Reject MCP request bodies above 256 KiB before the protocol stack buffers
  them, keep malformed responses bounded and refuse new operations during
  shutdown.
- Cancel active operations within a hard shutdown deadline while preserving
  existing no-replay and `effect_possible` behavior.
- Add repeated fresh-connection SSH and disposable Chromium-session endurance
  coverage, malformed/chunked request tests, capacity tests and real container
  restart evidence.
- Complete bilingual standalone, ACP/AEP, backup, restore, upgrade and final
  HAOS acceptance guidance. Version 0.7.0 remains a candidate until that
  acceptance permits the 1.0.0 production-data cutoff.

## 0.6.2

- Persist the Activity journal in SQLite so operational events survive an App
  restart.
- Retain only the latest 500 payload-free, non-sensitive metadata events.
- Add the table directly to the disposable generation-one development schema,
  without a migration or generation change.

## 0.6.1

- Prevent password, hidden, file-upload and download elements from receiving
  opaque actionable references in accessibility snapshots.
- Recheck the same sensitive-element contract immediately before dispatch as a
  second fail-closed layer.
- Extend real Chromium and external HAOS acceptance coverage for these fields.
- Record successful real-HAOS Lot 3C acceptance across target authority,
  interactive actions, stale/concurrent calls, browser confinement and the
  complete ACP/AEP execution path with clean session shutdown.

## 0.6.0

- Implement Lot 3C with target-scoped relative navigation and opaque-reference
  click, fill, select and bounded key actions.
- Bind every element reference to its namespace session, credential generation,
  page generation, backend node and expected accessible role/name; invalidate
  the complete reference generation after every attempted action.
- Mark all interactive operations effect-capable, never retry them, and return
  an ambiguous effect-possible error when a response is lost after dispatch.
- Install a disposable per-session Chromium network policy which blocks unknown
  navigation, iframe, resource and WebSocket destinations by default.
- Reject password, hidden and file-field filling and expose no caller URL,
  selector, script, upload, download, credential or browser-preference surface.
- Add prominent bilingual target-account authority and disabled-TLS warnings.
- Add a disposable external Docker acceptance bench for real HAOS Lot 3C
  testing without involving or polluting ACP/AEP.

## 0.5.4

- Align the Activity journal with the shared ACP/AEP five-column presentation:
  Date, Event, Category, Status and Source.
- Render the event code and safe MCP client/tool context as secondary technical
  metadata, and use the suite's common translated status badges.

## 0.5.3

- Add bilingual `app_started`, `app_ready` and `app_stopped` markers to the
  bounded, payload-free Activity journal.
- Keep the existing runtime journal, polling behavior and MCP boundaries
  unchanged while aligning lifecycle visibility with ACP and AEP.

## 0.5.2

- Adds a Dockerized black-box Lot 3B acceptance runner outside the add-on image, avoiding ACP tasks, reports and audit pollution while testing live HAOS session isolation, rotation, revocation, expiry and fresh browser profiles.
- Keeps control sessions alive during human rotation/revocation pauses so the 30-second inactivity test limit cannot create a false isolation failure.
- Records Lot 3B acceptance on real HAOS.
- Clears stale publication errors whenever the publication drawer is reopened.
- Reorders navigation so MCP access precedes SSH targets and capabilities.
- Replaces the decorative status drawer and duplicate application tile with a live service-status badge backed by the administration status endpoint.
- Adds a bilingual, polling Activity view containing only bounded runtime metadata: source address, client key, tool name, adapter, outcome and duration. Payloads, results and credentials are never retained or displayed.

## 0.5.1

- Keeps generated Web tools available for explicit MCP publication while excluding them from the SSH capability administration view.
- Removes the inapplicable SSH edit/delete controls and undefined SSH metadata previously rendered for Web tools.

## 0.5.0

- Implements Lot 3B with target-scoped `web_<target>_open`, `web_<target>_snapshot`, `web_<target>_wait` and `web_<target>_close` read-only MCP capabilities.
- Adds process-memory Chromium sessions bound to namespace, credential generation and target, with random opaque handles, per-session locking, bounded accessibility snapshots and known-secret redaction.
- Adds none, HTTP Basic and administrator-configured bounded form authentication; credentials remain encrypted at rest and never enter MCP schemas or results.
- Unifies cleanup for close, failure, namespace rotation/revocation and application shutdown, while fresh profiles prevent cookie, storage and history reuse.
- Activates the bilingual Sessions administration view and reports active sessions without exposing handles or browser content.
- Adds regression coverage for namespace/generation isolation, concurrent-call rejection, secret redaction, owner-scoped rotation cleanup and disposable profiles.

All notable changes to MCP Capability Bridge will be documented in this file.

## 0.4.6

### Fixed

- Replace the obsolete Lot 2-only status scope with the currently available bounded SSH and confined Web adapters in FR/EN.

### Validation

- The generated technical-key UX micro-lot from 0.4.5 was accepted on real HAOS: hidden fields, collision handling and rename stability all passed.

## 0.4.5

### Changed

- Generate normalized, collision-safe technical keys in the backend when MCP clients, SSH/Web targets or SSH capabilities are created without an explicit key.
- Remove technical-key fields from ordinary administration drawers while retaining generated keys as stable read-only operational metadata.
- Keep explicitly supplied API keys supported, and keep every key immutable when a display name is edited.

### Tests

- Cover accent and punctuation normalization, fallback and length bounds, namespace/target collisions, target rename stability, generated SSH tool names and capability rename stability.

## 0.4.4

### Fixed

- Allow Chromium to read the `/usr/share/fonts/` and `/usr/share/fontconfig/` directory roots themselves, in addition to their contents.
- Preserve the existing targeted AppArmor policy and all browser, network, and MCP behavior.

### Validation

- Lot 3A was accepted on real HAOS: Web target persistence, repeated browser connectivity, network and redirect confinement, absence of Web MCP tools, SSH non-regression, failure recovery and clean AppArmor operation all passed.
- Added a separately bounded planned UX micro-lot for backend-generated, stable technical keys; no key behavior changes in 0.4.4.

## 0.4.3

### Fixed

- Allow Chromium to open the `/proc/` directory itself, as required by its Linux process utility before browser startup.
- Allow targeted read access to the installed Fontconfig configuration and cache roots used by headless Chromium.
- Keep Chromium arguments, network policy, MCP behavior, and all other AppArmor permissions unchanged.

## 0.4.2

### Fixed

- Apply the configured App log level to the `mcp_capability_bridge` logger so `MCB_BROWSER_DIAG` details are actually emitted in DEBUG and suppressed at INFO.
- Keep Selenium and urllib3 at WARNING independently of the App level to prevent their unsanitized request payloads from reaching DEBUG logs.

## 0.4.1

### Fixed

- Capture bounded, sanitized ChromeDriver/Chromium diagnostics under the stable `MCB_BROWSER_DIAG` DEBUG prefix when a HAOS browser session aborts.
- Convert Selenium session termination into the stable `browser_session_failed` API/UI error instead of an unhandled ASGI traceback.
- Preserve deterministic driver, process, diagnostic-file and disposable-profile cleanup on browser startup or navigation failure.

## 0.4.0

### Added

- Added pinned Alpine Chromium 151.0.7922.108, matching ChromeDriver and Selenium 4.46.0 with executable inventory/AppArmor drift validation.
- Added the disposable browser runtime gate: UID 1000, bounded launch, fresh `/tmp` profiles, startup stale-profile cleanup, deterministic shutdown, disabled downloads/popups/background services and no writes under `/data`.
- Added static Web targets with explicit origin categories, administrator-confirmed DNS addresses, DNS-rebinding refusal, TLS policy and session lifetime limits.
- Added bilingual responsive Web target administration and an explicit disposable browser connectivity test while publishing zero Web MCP tools.

### Security

- Chromium uses the HAOS container/AppArmor boundary with no Linux capabilities and `no-new-privileges`; its unavailable container-internal sandbox is explicitly disabled rather than silently assumed.
- Browser resolution is pinned to confirmed addresses and all unlisted hostnames resolve to `~NOTFOUND`; unsupported schemes and origin-category escalation fail closed.

## 0.3.0

### Added

- Added the bounded SSH adapter with password or private-key authentication encrypted at rest, fresh connections, no PTY/agent/forwarding/stdin/environment map, and deterministic cleanup.
- Added two-step host-key enrollment and explicit pinned-key rotation, SSH target/capability CRUD, and namespace publication through the existing generic MCP contract.
- Added absolute executable plus POSIX-token templates, scalar ACP-compatible schemas, per-call timeouts, separate bounded stdout/stderr drainage, secret redaction and explicit `effect_possible` failures.
- Added bilingual Ingress target, SSH capability and MCP access workflows using the established responsive right-drawer pattern.
- Added real SSH fixture tests for host-key refusal, password/private-key authentication, hostile token quoting, bounded output, timeouts, cleanup and fresh connections.
- Added a contract test proving that the current ACP discovers and invokes a real published SSH capability without Bridge-specific handling.

### Security

- Target and capability mutations are refused while the target is in use, and dispatch resolves the publication again under its lease to close administration races.
- Clear authentication secrets, arguments and remote output are neither persisted nor logged; known credentials echoed by a remote command are redacted from returned output.
- The SSH adapter exposes no caller-controlled command head or generic shell-command primitive.

### Acceptance

- Lot 2 was accepted on real HAOS: restricted SSH target/capability creation, direct and ACP/AEP invocation, fresh repeated connections, two-client namespace isolation, disable/re-enable, `In use` protection and restart persistence all passed without application error, credential disclosure or AppArmor denial.

## 0.2.0

- Validate private-key Unix modes under the unprivileged service identity so the container smoke test preserves its deliberate `DAC_OVERRIDE` removal.
- Keep credential-persistence and ACP rotation contract tests deterministic for URL-safe secrets and rejected sessions.

### Added

- Added the authenticated MCP 1.28.1 Streamable HTTP endpoint with an intentionally empty production adapter registry.
- Added isolated MCP client namespaces with 256-bit one-time Bearer credentials, indexed HMAC-SHA-256 verification, constant-time comparison, rotation, revocation and revoke-before-archive lifecycle.
- Added separate atomic private keys for credential verification and authenticated target-secret encryption; clear credentials and target secrets are never stored.
- Added generic static adapter, target, capability and namespace-publication contracts with ACP-compatible tool-name and JSON Schema validation.
- Added namespace-scoped inventory revisions, `tools/list_changed` notification support, global/per-namespace operation limits, shared counters and emergency cancellation on credential rotation/revocation.
- Added functional MCP Clients, Targets and MCP Access views with one-time credential drawers and archived-client filtering.
- Added real contract tests against the current ACP MCP connector, including empty discovery, test-double publication/call, cross-namespace isolation and credential rotation.

### Security

- Public administration routes remain absent from port 8098, while `/mcp` rejects missing, unknown, rotated, revoked and archived credentials.
- AppArmor now permits only the two exact Bridge private-key files and their atomic temporary names in `/data/private`.

### Acceptance

- Lot 1 was accepted on real HAOS: two isolated MCP clients and ACP connected successfully, empty inventories remained isolated, credential rotation/revocation/archive behavior was immediate, configuration survived restart, and logs contained no secret, application error or AppArmor denial.

## 0.1.0

### Added

- Added the installable HAOS App shell with synchronized metadata, authoritative assets and bilingual installation documentation.
- Added one unprivileged Python runtime owning isolated Ingress 8099 and public 8098 ASGI applications.
- Exposed only non-sensitive liveness/readiness routes on the public surface; MCP remains intentionally absent until Lot 1.
- Added generation-one metadata-only SQLite initialization and graceful shared-listener shutdown.
- Added the ACP/AEP visual foundation with FR/EN, light/dark themes, stable scrollbar geometry, responsive navigation, top-right action and accessible right drawer.
- Added a bounded AppArmor profile based on observed ACP/AEP S6 runtime executables and exact Bridge persistence paths.
- Added Lot 0 unit, repository, image, listener-isolation, restart and executable-inventory validation.

### Acceptance

- Lot 0 was accepted on real HAOS: both listeners ran under one PID, Ingress navigation and drawer behavior were correct, FR/EN and light/dark modes worked, mobile and desktop layouts remained stable, and stop/restart completed without error or AppArmor denial.
- Repository validation now requires the final HAOS-accepted Lot 0 status instead of its former pre-acceptance status.

### Design

- Reframed the Bridge as an independent, adapter-oriented MCP server that also integrates with ACP/AEP through their existing generic MCP boundary.
- Made isolated multi-client MCP namespaces, one-time credentials, publication boundaries and per-namespace Web sessions foundational requirements.
- Defined the initial statically packaged SSH and Web interactive adapters without enabling arbitrary runtime plugins.
- Clarified that Web authority is exactly the authority of the configured target account and must be presented as such to administrators.
- Added explicit SSH host-key enrollment, Web origin/network confinement, stale-reference protection, ambiguous-effect handling and secret/result sensitivity rules.
- Aligned the future HAOS Ingress administration UI with ACP/AEP conventions, including FR/EN, light/dark themes, right drawers, top-right actions and stable scrollbar behavior.
- Split browser delivery into packaging/confinement, read-only sessions and interactive-action lots, with real generic-client and ACP/AEP interoperability gates throughout.
- Added a dedicated threat model and replaced the previous implementation sequence with bounded acceptance-driven lots.
