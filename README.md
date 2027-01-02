# Merdd – STEM Hub

Merdd is an independent STEM learning platform created by David for Nigerian high-school students.

## Production deployment

- Cloudflare Pages project: `merdd`
- Production URL: https://merdd.pages.dev
- Production branch: `main`
- Build process: extracts `Merdd-Labs-v10-release-candidate.zip`, applies the maintained deployment patches, validates the Research sync race conditions, and publishes the resulting `dist/` directory.
- The Pages build injects the production Research Worker URL into `config.js`; the source ZIP intentionally keeps that value blank.

## Research synchronization service

- Cloudflare Worker: `merdd-lab-sync`
- Research is the only Merdd feature that synchronizes with the server.
- The existing SQLite-backed `LabRoom` Durable Object is the production source of truth for Research records and immutable rich-manuscript chunks.
- Research drafts, published records, rich manuscript sections, revisions and synchronization metadata use the existing authenticated records API, revision checks, offline queue and live WebSocket channel.
- The production Worker accepts and broadcasts only `research` and `research-doc` records.
- The existing Worker secrets and Durable Object namespace binding are retained.
- R2 is not required or used by this synchronization path.
- The `merdd-research` D1 schema is a staged, unbound design artifact; it is not queried by the production Worker and is not required for Research synchronization.
- All other Merdd modules remain device-local. They must not be added to the Research synchronization pipeline.
- MERDD QUEST is deferred from the current release and is not part of this backend scope.

## Product scope

Merdd provides a single workspace for research, study, and STEM exploration. David is the sole creator.

Mobile interface refinements are applied through the production build patch pipeline.
