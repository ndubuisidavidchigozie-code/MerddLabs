# Merdd – STEM Hub

Merdd is an independent STEM learning platform created by David for Nigerian high-school students.

## Production deployment

- Cloudflare Pages project: `merdd`
- Production URL: https://merdd.pages.dev
- Production branch: `main`
- Build process: extracts `Merdd-Labs-v10-release-candidate.zip`, applies the verified deployment patches, and publishes the resulting `public/` directory.

## Research synchronization service

- Cloudflare Worker: `merdd-lab-sync`
- Research is the only Merdd feature that synchronizes with the server.
- Research metadata and revision history are stored in the dedicated Cloudflare D1 database `merdd-research`.
- Manuscript versions and research attachments are designed for Cloudflare R2 object storage.
- The existing Durable Object remains responsible for authenticated live connections and synchronization notifications during the transition.
- All other Merdd modules remain device-local. They must not be added to the Research synchronization pipeline.
- MERDD QUEST is deferred from the current release and is not part of this backend scope.
- The existing secret and Durable Object bindings are retained across Worker deployments.

## Product scope

Merdd provides a single workspace for research, study, practice, and STEM exploration. David is the sole creator.


Mobile interface refinements are applied through the production build patch pipeline.
