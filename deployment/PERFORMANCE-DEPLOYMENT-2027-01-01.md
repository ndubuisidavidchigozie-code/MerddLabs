# Mobile performance deployment

This commit triggers a Cloudflare Pages build after the service-worker installation patch was added to the project build command. The patch bumps the service-worker cache version and stops precaching the full Nigeria atlas, large optional vendor bundles, and MathJax font manifest during installation. Those assets remain available on demand and are cached when requested.
