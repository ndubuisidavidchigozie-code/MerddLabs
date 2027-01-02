# Merdd authentication staging

This environment is isolated from production.

- Pages preview branch: `feature/google-auth-rbac`
- Preview origin: `https://feature-google-auth-rbac.merdd.pages.dev`
- Staging Worker: `https://merdd-auth-staging.david35ij.workers.dev`
- Google OAuth client ID: `727015639349-muqrqk29hbcgcjoauivjmi0q08491oik.apps.googleusercontent.com`
- Durable Object binding: `MERDD_ROOM` (SQLite class `LabRoom`, migration tag `staging-v1`)

The Pages preview build installs Pillow for the avatar sprite patcher and only runs the authentication patch on the staging branch. The Pages project only creates preview deployments for the authentication branch. Its production branch remains `main`; production build and environment variables are not changed by this staging setup. The branch-only build step applies `deployment/patch-google-auth.py` using the preview environment variables.

## Required Worker secrets

Before using registration or sign-in, configure these three secrets on the `merdd-auth-staging` Worker in Cloudflare Dashboard → Workers & Pages → merdd-auth-staging → Settings → Variables and Secrets. Add each as an encrypted Secret, not a plaintext variable:

- `MERDD_SESSION_SECRET`: generate a unique random value with at least 32 characters.
- `MERDD_PUBLISH_CODE`: the staging-only app access/publish code. Do not reuse the production code.
- `MERDD_ADMIN_BOOTSTRAP_CODE`: a different, staging-only one-time administrator bootstrap code.

Do not put these values in Git, the Pages build variables, screenshots, or chat messages. The bootstrap code is required only when creating the initial owner administrator account. The publish code is used by the app access endpoint.

The Worker already has the staging OAuth client ID, owner email and exact preview CORS origin as non-secret bindings. It has its own Durable Object namespace created by the staging Worker migration; it does not bind to production storage.

## Verification status

The authentication/RBAC CI suite passed on the branch before the Cloudflare staging configuration update. Live browser tests have not yet run. They must cover student and owner registration, account sign-in, account/admin password recovery, role enforcement, and Research sync after the three secrets are configured and the preview deployment is healthy.
