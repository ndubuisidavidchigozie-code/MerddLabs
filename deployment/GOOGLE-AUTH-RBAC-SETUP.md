# Merdd Google Authentication and RBAC — deployment and release checklist

This feature is being developed on the draft branch `feature/google-auth-rbac`. Production remains on `main`. Do not merge or deploy until the release gates below are complete.

## Worker configuration

Set these plain-text variables on the `merdd-lab-sync` Worker:

| Variable | Required value |
|---|---|
| `GOOGLE_CLIENT_ID` | The Merdd Google OAuth Web Client ID |
| `MERDD_OWNER_EMAIL` | `david35ij@gmail.com` |
| `MERDD_ALLOWED_ORIGIN` | Exact Pages origin: `https://merdd.pages.dev` |

Configure these as **Cloudflare Worker secrets**, never as source files or frontend configuration:

| Secret | Requirement |
|---|---|
| `MERDD_SESSION_SECRET` | At least 32 characters; used for signed sessions and keyed IP hashes |
| `MERDD_PUBLISH_CODE` | Existing app-wide access passcode; retain the currently configured value unless deliberately rotated |
| `MERDD_ADMIN_BOOTSTRAP_CODE` | New high-entropy one-time owner-registration code, at least 16 characters |

The first owner registration must supply the bootstrap code and a separate administrator password. Do not reuse an old short administrator proof code. Do not commit or paste any secret into this repository. The public Google OAuth client ID is not a secret; a Google client secret is not required.

Example secret setup (run from the Worker project directory, entering each value only when Wrangler prompts):

```bash
npx wrangler secret put MERDD_SESSION_SECRET
npx wrangler secret put MERDD_PUBLISH_CODE
npx wrangler secret put MERDD_ADMIN_BOOTSTRAP_CODE
```

Generate a new high-entropy bootstrap code in a trusted password manager or secure random generator. Store it securely for the one-time owner registration. Do not put it in `wrangler.toml`, `config.js`, a README, or chat.

## Google OAuth

The browser uses Google Identity Services with the public OAuth client ID. The Worker verifies the ID-token RS256 signature against Google's published signing keys, then checks issuer, audience, expiry, issued-at time, verified email and the per-authentication nonce. Configure the exact Pages origin as an authorized JavaScript origin in the Google Cloud OAuth client.

## v10 release integration

The tracked v10 archive contains `merdd-phase4/public` and `merdd-phase4/cloudflare`. Run the patcher after extracting the archive:

```bash
python deployment/patch-google-auth.py /path/to/extracted/merdd-phase4/public
```

The patcher installs the account client and four Worker modules, creates the supplied avatar-symbol sprite, configures the public Worker URL and Google client ID, and sets the Pages origin. It does not write Cloudflare secrets into the archive. Pillow is required to generate the WebP sprite:

```bash
python -m pip install Pillow
```

The automated v10 integration gate is now passing: GitHub Actions run [53288720786](https://github.com/ndubuisidavidchigozie-code/MerddLabs/actions/runs/53288720786) extracted the tracked archive, applied the patcher, verified the account client/avatar sprite and four Worker modules, checked frontend/Worker configuration, and ran JavaScript syntax checks over the patched frontend and Worker files. The identity/RBAC regression tests in that workflow also passed.

This CI result is not a browser test or a live Cloudflare test.

## Authentication and authorization behaviour

- Google identity is verified server-side; a Google subject is permanently linked to one Merdd account.
- New accounts require a Merdd account password. The initial owner additionally requires a distinct administrator password and the one-time bootstrap secret.
- Passwords are hashed server-side using PBKDF2-SHA256 (310,000 iterations, unique 128-bit salt, 256-bit derived key); plaintext credentials are not persisted.
- Password sign-in resolves an existing Google-linked account and cannot register or rebind an identity.
- Administrator operations require a separate administrator password and a signed 10-minute step-up token. The server re-checks the current role and account state on each privileged request.
- Account and administrator password recovery require fresh Google identity verification and a one-time, ten-minute challenge. Administrator-password recovery also requires the current Merdd account password.
- Successful password resets increment the credential version and revoke existing sessions, including sessions on other devices.
- Only Research records are synchronized. Research deletion is authorized at the Durable Object storage boundary for administrators only.
- Account deletion + ban, promotion/revocation, suspension/restoration, profile changes and blocking an email before registration are audited. The owner account is protected and the last active administrator cannot be removed.

## Known release blockers

- Profile-picture policy is role-specific and implemented in the account client: students choose only from the supplied preset avatar symbols during registration; administrators can upload a profile picture from their device gallery through the administrator panel. Do not expose gallery upload to student accounts.
- Browser-level end-to-end tests remain outstanding for registration, Google sign-in, password sign-in, recovery, administrator step-up/enrollment, role changes, suspension, deletion/ban and avatar workflows.
- Durable Object integration tests remain outstanding for schema migration, persistent account records, rate limits, concurrent unique-name registration, recovery challenge consumption, and cross-device session revocation.
- Configure and verify the Cloudflare variables/secrets in a non-production environment; test the exact Pages origin and Worker URL before rollout.
- Back up the Durable Object data and test restore procedures before production migration.

## Session rollout note

The current session verifier requires a credential-version claim. Sessions minted by earlier Worker versions do not contain that claim and will be rejected after this Worker is deployed. Users will need to sign in again after rollout. This is an intentional security invalidation; communicate it before deployment.

## Deployment order

1. Verify the role-specific avatar flows (preset-only for students; device-gallery upload for administrators) and complete all browser/Worker integration tests.
2. Configure variables and secrets on the non-production Worker.
3. Deploy and test the Worker and Durable Object migration in the non-production environment.
4. Apply the patch to the release archive and test the resulting PWA against that Worker.
5. Back up production Durable Object data and review the session reauthentication notice.
6. Only after explicit release approval, deploy Worker then Pages. Keep the PR draft and production unchanged until approval.
