# Merdd Google Authentication and RBAC — deployment prerequisites

This feature is being developed on `feature/google-auth-rbac`. Do not deploy it to production until the frontend patch, Worker tests, and authorization tests have all passed.

## Worker variables and secrets

Configure these on the `merdd-lab-sync` Worker before enabling the new login flow:

| Name | Type | Value |
|---|---|---|
| `GOOGLE_CLIENT_ID` | Plain-text variable | The Merdd Google OAuth Web Client ID |
| `MERDD_OWNER_EMAIL` | Plain-text variable | `david35ij@gmail.com` |
| `MERDD_ADMIN_BOOTSTRAP_CODE` | Secret | A newly generated, high-entropy one-time administrator bootstrap code (at least 16 characters) |

The existing `MERDD_SESSION_SECRET`, `MERDD_PUBLISH_CODE`, and `MERDD_ALLOWED_ORIGIN` settings must remain configured. Do not replace or expose them as client-side values.

The previous short administrator proof code must not be reused as the bootstrap secret. Keep the new bootstrap code in Cloudflare as a secret; do not commit it, put it in `config.js`, or paste it into source control.

## Pages frontend configuration

The release archive currently ships with an empty `syncBaseUrl`. Before applying the frontend patch or publishing Pages, set `window.MERDD_CONFIG.syncBaseUrl` to the HTTPS base URL of the deployed `merdd-lab-sync` Worker (for example, `https://<your-worker>.<your-subdomain>.workers.dev`, using the actual deployed hostname). The account client refuses to open the workspace when this endpoint is empty. Keep the Google client ID in `config.js`; never put the administrator bootstrap code or Worker secrets in frontend configuration.

## Google OAuth client

The browser uses Google Identity Services with the public OAuth client ID. The Worker validates the ID-token RS256 signature against Google's published signing keys, then checks issuer, audience, expiry, issued-at time, verified email, and the per-login nonce. No Google client secret is required or stored.

Ensure the OAuth client has the exact production Merdd origin configured as an authorized JavaScript origin before rollout.

## Release patch

After extracting the current release archive, run:

```bash
python deployment/patch-google-auth.py /path/to/extracted/merdd-phase4/public
```

The patch installs the Google account onboarding module, generates a square-cell WebP sprite from the supplied 20-symbol sheet (preserving artwork proportions), adds the public client ID, separates the shared passcode session from the Google account session, and binds local student data to stable account IDs. The patch script requires Pillow (`python -m pip install Pillow`). The existing David and Mercy Lab Duo artwork is not replaced.

## Administrator account controls

After the account client is installed, an active administrator sees an **Admin** control in the workspace header. The Administration panel provides the registered-account list, account status/role controls, student avatar selection, a form to block a Google email before registration, the blocked-identity list, and recent audit history.

**Delete + permanently ban** records the verified Google email and Google subject in the Durable Object ban table, writes an audit event, and deletes the user row atomically. Subsequent sign-in/registration attempts for that email or Google subject are rejected. The owner account is protected, and the last active administrator cannot be deleted.

The administrator's own uploaded profile image is center-cropped in the browser to 512×512 WebP, size-limited, validated by the Worker, persisted in the Durable Object, and displayed with a circular mask. Student accounts use the approved 20-symbol avatar set; administrators can change a student's symbol from the Administration panel.

## Security gates before production

- Run `node --check` on all Worker modules.
- Run `node --test tests/identity.test.js tests/identity-security.test.js`.
- Add browser-level tests for first registration, returning sign-in, owner bootstrap, duplicate display names, student/admin authorization, account suspension, and Research deletion.
- Verify a student cannot delete a Research record by changing the request manually or calling the batch endpoint.
- Verify admin revocation and suspension take effect on the next request, without waiting for a session token to expire.
- Verify audit rows contain the actor and the pre-/post-action values.
- Configure the Worker variables/secrets and deploy the Worker before deploying the Pages frontend.
- Keep production on the previous release until all gates pass.

## Password authentication implementation status

Implemented on this draft branch:

- Every new registration requires a Merdd account password and confirmation.
- The initial owner registration additionally requires a distinct administrator password and confirmation. The backend rejects matching account/admin passwords and rejects administrator credentials on student registrations.
- Passwords are hashed server-side using PBKDF2-SHA256 with 310,000 iterations, unique 128-bit salts and 256-bit derived keys. Plaintext passwords are not stored.
- Account password sign-in resolves an existing account by its verified Google email; it cannot create or rebind an account.
- Account and administrator password attempts have separate IP-based throttling windows.
- Administrator authentication issues a signed 10-minute step-up token. All public administrator endpoints require that token and re-check the user's current role/state.
- Public account objects and registration audit records omit password hashes and salts.
- The registration UI contains account password fields, owner-only administrator password fields, and an email/password sign-in form.
- CI now syntax-checks the Worker modules and account client. The latest run passed 18 tests with 0 failures: https://github.com/ndubuisidavidchigozie-code/MerddLabs/actions/runs/53285801370

Still outstanding before production:

- Add a secure administrator-password enrollment flow for accounts promoted to administrator after initial setup.
- Add password recovery/reset and safe credential-change flows.
- Replace the browser-native administrator password prompt with a designed in-app dialog.
- Apply the account patch to the actual v10 release archive and test the full registration/sign-in/admin flows in a browser.
- Run Cloudflare Durable Object integration tests, including migrations, rate limits, duplicate Google identity, password sign-in and immediate role revocation.
- Configure and verify Worker secrets/variables and the Pages Worker URL.
- Do not merge or deploy until all outstanding gates pass. Production remains unchanged.

