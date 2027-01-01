# Pages sync configuration correction

The Cloudflare Pages build now generates `config.js` with valid JavaScript string literals and runs `node --check dist/config.js` before deployment. The production Worker URL is configured in the generated file; no secrets are included.
