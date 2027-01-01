# Research paper and article synchronization

Implementation note — 2027-01-01

## Data model
- Article metadata is synchronized as a mutable `research` manifest, using the existing revision compare-and-swap checks.
- Rich manuscript sections are serialized into versioned, content-addressed `research-doc` chunks.
- Chunks are immutable. The article manifest references the exact document version, chunk count and serialized character count.
- The client queues document chunks before queuing the manifest. A client only restores a document after validating all referenced chunks and the reconstructed document.
- Draft/published state remains separate from synchronization state. Queueing or receiving a sync record must not silently publish a draft.

## Client behaviour
- Autosaves and explicit publishing enqueue both article metadata and the rich document.
- Shared article records are marked with transport metadata (`syncScope`) without forcing their publication state to published.
- Startup refresh reconstructs complete documents into the active profile's IndexedDB store.
- Emry's in-library search now indexes full rich-document sections, not only the short metadata content field.
- Graph, geometry and whiteboard state remain local-only.

## Limits and integrity
- Manuscript sync is capped at 960,000 Unicode code points per serialized document.
- Chunks are capped at 20,000 code points; this keeps each UTF-8 payload beneath the Worker record size ceiling.
- The client rejects incomplete or inconsistent chunk manifests rather than reporting a complete library refresh.
- Old versioned chunks are retained for now. Garbage collection must only be added with reference-aware deletion and verification.

## Verification completed
- Node syntax checks passed for modified modules.
- `tests/streaks/server_sync_test.js` passed, including CAS conflicts, idempotent retries, immutable document chunks, batch conflicts, and local-only record rejection.
- Local sync harness passed chunk ordering, payload-size bounds, draft-state preservation, manifest restoration and rich-text integrity.
- Clean release-archive extraction + shared-library patch + research sync patch passed, with syntax checks.

## Verification still required
- A real two-device browser acceptance test has not yet been completed. Verify draft creation, full section restoration, cross-device edits, publication state, reconnect and conflict handling on separate sessions before calling this feature production-verified.
