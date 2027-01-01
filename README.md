# Merdd – STEM Hub

Merdd is an independent STEM learning platform created by David for Nigerian high-school students.

## Production deployment

- Cloudflare Pages project: `merdd`
- Production URL: https://merdd.pages.dev
- Production branch: `main`
- Build process: extracts `Merdd-Labs-v10-release-candidate.zip`, applies the verified deployment patches, and publishes the resulting `public/` directory.

## Shared synchronization service

- Cloudflare Worker: `merdd-lab-sync`
- Durable Object: `LabRoom` using the existing SQLite namespace.
- The Worker verifies the shared passcode, manages access sessions, and synchronizes supported shared records.
- Research metadata and immutable, versioned manuscript chunks are supported. Other supported records include derivations, experiments, progress, quiz/game scores, and supported map/body runs.
- Graph, Geometry, and Whiteboard work remain device-local.
- The existing secret and Durable Object bindings are retained across Worker deployments.

## Product scope

Merdd provides a single workspace for research, study, practice, and STEM exploration. David is the sole creator.


Mobile interface refinements are applied through the production build patch pipeline.
