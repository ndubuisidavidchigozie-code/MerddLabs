# Merdd Cloudflare Pages configuration

The Pages build extracts the public application from `Merdd-Labs-v10-release-candidate.zip` and writes `dist/config.js` with the production Worker endpoint.

The generated JavaScript must use ordinary double-quote characters around string values. Do not escape those quotes inside the shell single-quoted `printf` argument.

Production sync endpoint: `https://merdd-lab-sync.david35ij.workers.dev`

Worker secrets must remain configured in Cloudflare Workers and must never be copied into frontend assets.
