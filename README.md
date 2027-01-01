# Merdd – STEM Hub

Independent STEM learning platform.

## Deployment

- Cloudflare Pages project: `merdd`
- Production branch: `main`
- Build process: extracts `Merdd-Labs-v10-release-candidate.zip`, locates the included `public/` directory, and publishes its contents.
- The GitHub Pages workflow is retained as a separate deployment path.

## Important status

The frontend deployment does not imply that the Cloudflare API Worker, authentication, database, or live synchronization are deployed. Those services must be configured and verified separately.
