(function () {
  'use strict';
  window.Merdd = window.Merdd || {};
  var M = window.Merdd;
  var TOKEN_KEY = 'merdd_identity_token_v1';
  var USER_KEY = 'merdd_identity_user_v1';
  var endpoint = String((window.MERDD_CONFIG && window.MERDD_CONFIG.syncBaseUrl) || '').replace(/\/$/, '');
  var clientId = String((window.MERDD_CONFIG && window.MERDD_CONFIG.googleClientId) || '');
  var callback = null;
  var nonce = '';
  var pendingCredential = '';
  var recoveryState = null;
  var selectedAvatar = 'knight';
  var activeUser = null;
  var adminToken = '';
  var adminTokenExpiresAt = 0;
  var stylesAdded = false;
  var avatars = [
    ['knight','Chess Knight'],['owl','Owl'],['eagle','Eagle'],['star','Star'],
    ['bulb','Light Bulb'],['crown','Crown'],['fox','Fox'],['mountain','Mountain'],
    ['telescope','Telescope'],['phoenix','Phoenix'],['hourglass','Hourglass'],['rook','Rook'],
    ['atom','Atom'],['lightning','Lightning'],['chess-piece','Chess Piece'],['infinity','Infinity'],
    ['wolf','Wolf'],['gear','Gear'],['diamond','Diamond'],['upward-arrow','Upward Arrow']
  ];

  function storageRead(key) { try { return window.localStorage.getItem(key) || ''; } catch (error) { return ''; } }
  function storageWrite(key, value) { try { window.localStorage.setItem(key, value); return true; } catch (error) { return false; } }
  function storageClear() { try { window.localStorage.removeItem(TOKEN_KEY); window.localStorage.removeItem(USER_KEY); } catch (error) {} }
  function escapeHtml(value) { return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function makeNonce() {
    var bytes = new Uint8Array(24);
    window.crypto.getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (value) { return value.toString(16).padStart(2, '0'); }).join('');
  }
  function fetchJson(body) {
    return window.fetch(endpoint + '/api/auth/google', {
      method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
    }).then(async function (response) {
      var payload = null;
      try { payload = await response.json(); } catch (error) {}
      return {response:response, payload:payload};
    });
  }
  function addStyles() {
    if (stylesAdded) return;
    stylesAdded = true;
    var style = document.createElement('style');
    style.textContent = `
      .account-screen{z-index:10002}
      .account-card{width:min(100%,560px);max-height:min(92dvh,900px);overflow:auto}
      .account-google-slot{display:flex;justify-content:center;min-height:48px;margin:24px 0 12px}
      .account-register{display:grid;gap:14px;margin-top:18px}
      .account-avatar-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
      .account-avatar-option{display:grid;gap:5px;justify-items:center;padding:7px 3px;border:1px solid rgba(125,211,252,.17);border-radius:12px;background:rgba(255,255,255,.035);color:#cbd5e1;font-size:.65rem;cursor:pointer}
      .account-avatar-option[aria-pressed=true]{border-color:#3b82f6;background:rgba(59,130,246,.18);box-shadow:0 0 0 1px rgba(59,130,246,.28)}
      .account-avatar-art{width:46px;height:46px;aspect-ratio:1;border-radius:50%;overflow:hidden;border:1px solid rgba(125,211,252,.34);box-shadow:0 3px 12px rgba(0,0,0,.32),inset 0 0 0 1px rgba(255,255,255,.06);background-image:url("./avatars/avatar-symbol-sheet.webp");background-size:400% 500%;background-repeat:no-repeat;background-color:#0a0e17}
      .account-error{color:#fca5a5;font-size:.82rem;min-height:1.2em}
      .account-email{font-size:.82rem;color:#9bb0c9;overflow-wrap:anywhere}
      .account-admin-open{display:inline-flex;align-items:center;gap:8px;border:1px solid rgba(59,130,246,.45);background:rgba(59,130,246,.12);color:#dbeafe;border-radius:999px;padding:7px 12px;font-weight:700;cursor:pointer}
      .account-admin-avatar{display:block!important;width:42px!important;height:42px!important;min-width:42px!important;max-width:42px!important;min-height:42px!important;max-height:42px!important;aspect-ratio:1/1;box-sizing:border-box;flex:0 0 42px;border-radius:50%;object-fit:cover;object-position:center;overflow:hidden;border:1px solid rgba(125,211,252,.4);background:#0a0e17}.account-admin-open .account-admin-avatar{width:32px!important;height:32px!important;min-width:32px!important;max-width:32px!important;min-height:32px!important;max-height:32px!important;flex:0 0 32px}
      .account-admin-panel{width:min(100%,760px);max-height:min(94dvh,920px);overflow:auto}
      .account-admin-toolbar{display:flex;flex-wrap:wrap;gap:9px;margin:14px 0}
      .account-admin-list{display:grid;gap:10px;margin-top:14px}
      .account-admin-user{display:flex;gap:11px;align-items:center;padding:12px;border:1px solid rgba(148,163,184,.18);border-radius:14px;background:rgba(255,255,255,.035)}
      .account-admin-user-main{min-width:0;flex:1}
      .account-admin-user-main strong{display:block;overflow-wrap:anywhere}
      .account-admin-user-main small{display:block;color:#94a3b8;overflow-wrap:anywhere;margin-top:3px}
      .account-admin-user-actions{display:flex;gap:6px;flex-wrap:wrap}
      .account-admin-user-actions button,.account-admin-toolbar button,.account-admin-avatar-select{border:1px solid rgba(148,163,184,.24);border-radius:10px;padding:8px 10px;background:#17243a;color:#dbeafe;cursor:pointer;font-size:.75rem}
      .account-admin-avatar-select{max-width:130px;border:1px solid rgba(148,163,184,.24);border-radius:10px;padding:7px;background:#17243a;color:#dbeafe;font-size:.72rem}
      .account-admin-danger{border-color:rgba(248,113,113,.45)!important;color:#fecaca!important}
      .account-admin-status{font-size:.68rem;color:#9bb0c9;margin-top:3px}
      .account-admin-close{float:right;border:0;background:transparent;color:#cbd5e1;font-size:1.3rem;cursor:pointer}
      .account-admin-note{color:#94a3b8;font-size:.78rem;line-height:1.5}
      .account-admin-file{display:none}
      @media(max-width:480px){.topbar{flex-wrap:wrap;gap:8px}.topbar .brand-button{flex:1 1 100%;min-width:0}.topbar .brand-copy{min-width:0}.topbar .account-admin-open{flex:0 0 auto;min-width:0;max-width:100%}.account-admin-user{align-items:flex-start;flex-wrap:wrap}.account-admin-user-actions{width:100%;padding-left:53px}.account-admin-user-actions button{flex:1}}
      @media(max-width:390px){.account-avatar-grid{gap:5px}.account-avatar-option{font-size:.58rem}.account-avatar-art{width:38px;height:38px}}
    `;
    document.head.appendChild(style);
  }
  function showScreen(markup) {
    addStyles();
    if (M.Access && M.Access.setWorkspaceLocked) M.Access.setWorkspaceLocked(true);
    var old = document.getElementById('merdd-account-screen');
    if (old) old.remove();
    var screen = document.createElement('section');
    screen.id = 'merdd-account-screen';
    screen.className = 'access-screen account-screen';
    screen.setAttribute('role','dialog');
    screen.setAttribute('aria-modal','true');
    screen.innerHTML = '<div class="access-card account-card">' + markup + '</div>';
    document.body.appendChild(screen);
  }
  function showError(message) {
    var el = document.getElementById('account-error');
    if (el) el.textContent = message || '';
  }
  function saveSession(payload) {
    if (!payload || !payload.token || !payload.user || !payload.user.id) {
      showError('Merdd could not finish signing you in. Try again.');
      return false;
    }
    if (!storageWrite(TOKEN_KEY, payload.token) || !storageWrite(USER_KEY, JSON.stringify(payload.user))) {
      storageClear();
      showError('Your browser could not save your sign-in. Check that site storage is enabled, then try again.');
      return false;
    }
    activeUser = payload.user;
    mountAdminButton();
    var screen = document.getElementById('merdd-account-screen');
    if (screen) screen.remove();
    if (M.Access && M.Access.setIdentitySession) M.Access.setIdentitySession(payload.token, payload.user);
    if (typeof callback === 'function') callback(activeUser);
    return true;
  }
  function submitIdentity(profile) {
    return fetchJson({
      idToken:pendingCredential, nonce:nonce,
      displayName:profile && profile.displayName || '',
      avatarId:profile && profile.avatarId || '',
      bootstrapCode:profile && profile.bootstrapCode || '',
      accountPassword:profile && profile.accountPassword || '',
      accountPasswordConfirm:profile && profile.accountPasswordConfirm || '',
      adminPassword:profile && profile.adminPassword || '',
      adminPasswordConfirm:profile && profile.adminPasswordConfirm || ''
    }).then(function (result) {
      if (result.response.status === 428 && result.payload && result.payload.error === 'registration_required') {
        showRegistration(result.payload.email, !!result.payload.requiresAdministratorVerification);
        return;
      }
      if (!result.response.ok) {
        var messages = {
          administrator_verification_required:'The administrator verification code was not accepted. Check it and try again.',
          invalid_account_password:'Use a Merdd account password with at least 12 characters, then confirm it.',
          invalid_administrator_password:'Your administrator password must be at least 12 characters, match its confirmation, and differ from your Merdd password.',
          administrator_password_required:'Set a separate administrator password to finish setting up the owner account.',
          account_password_required:'Enter your Merdd account password to continue.',
          invalid_credentials:'That email and password do not match a Merdd account. Check them and try again.',
          rate_limited:'There have been too many attempts. Wait a little before trying again.',
          account_already_registered:'This Google account already has a Merdd account. Sign in instead.',
          display_name_taken:'That display name is already in use. Choose another one.',
          email_already_registered:'This email is already linked to a Merdd account. Contact the administrator if you need help.',
          account_not_found:'We could not find a Merdd account linked to this Google account. Register first.',
          account_banned:'This Google account cannot register for Merdd. Contact the administrator if you think this is a mistake.',
          account_suspended:'This Merdd account is currently suspended. Contact the administrator for help.',
          google_auth_not_configured:'Google sign-in is not available right now. Contact the administrator.',
          google_verification_unavailable:'Google sign-in could not be verified just now. Check your connection and try again.',
          google_signing_keys_unavailable:'Google sign-in is temporarily unavailable. Try again in a moment.',
          unverified_google_identity:'Google could not verify this sign-in. Make sure you are using the Google account linked to Merdd.',
          invalid_google_token:'Your Google sign-in could not be verified. Start again.',
          invalid_google_signature:'Google could not verify this sign-in. Start again.',
          unknown_google_signing_key:'Google sign-in could not be verified. Try again in a moment.',
          authentication_unavailable:'Merdd could not complete sign-in right now. Try again in a moment.'
        };
        var errorCode = result.payload && typeof result.payload.error === 'string' ? result.payload.error : 'invalid_error_response';
        var diagnostic = result.payload && typeof result.payload.diagnostic === 'string' ? result.payload.diagnostic : '';
        var message = messages[errorCode] || 'Merdd could not complete sign-in. Check your connection and try again.';
        if (window.console && typeof window.console.warn === 'function') {
          window.console.warn('[Merdd account sign-in]', {
            status: result.response.status,
            code: errorCode,
            stage: /^[a-z_]{3,48}$/.test(diagnostic) ? diagnostic : 'not supplied'
          });
        }
        showError(message);
        return;
      }
      saveSession(result.payload);
    }).catch(function () { showError('Could not reach the account service. Check your connection and try again.'); });
  }
  function renderAvatarOptions() {
    return avatars.map(function (item, index) {
      var col = index % 4;
      var row = Math.floor(index / 4);
      var x = [0,33.333,66.666,100][col];
      var y = [0,25,50,75,100][row];
      return '<button type="button" class="account-avatar-option" data-avatar="' + item[0] + '" aria-pressed="' + (item[0] === selectedAvatar ? 'true' : 'false') + '">' +
        '<span class="account-avatar-art" style="background-position:' + x + '% ' + y + '%"></span><span>' + item[1] + '</span></button>';
    }).join('');
  }
  function showRegistration(email, needsAdminProof) {
    showScreen(
      '<div class="access-brand"><img src="./icons/merdd-md-192.png" alt="M+D"><span><strong>merdd labs</strong><small>ACCOUNT REGISTRATION</small></span></div>' +
      '<p class="eyebrow">FIRST-TIME SETUP</p><h1>Create your Merdd account</h1>' +
      '<p class="account-email">Google account: ' + escapeHtml(email) + '</p>' +
      '<form id="account-registration" class="account-register" novalidate>' +
      '<div><label class="field-label" for="account-display-name">Unique display name</label><input class="field" id="account-display-name" name="displayName" minlength="2" maxlength="32" autocomplete="nickname" required placeholder="Choose a display name"></div>' +
      '<div><label class="field-label">Choose your avatar</label><div class="account-avatar-grid">' + renderAvatarOptions() + '</div></div>' +
      (needsAdminProof ? '<div><label class="field-label" for="account-bootstrap-code">Administrator verification code</label><input class="field" id="account-bootstrap-code" name="bootstrapCode" type="password" maxlength="128" autocomplete="off" required></div>' : '') +
      '<div><label class="field-label" for="account-password">Merdd account password (at least 12 characters)</label><input class="field" id="account-password" name="accountPassword" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div>' +
      '<div><label class="field-label" for="account-password-confirm">Confirm Merdd account password</label><input class="field" id="account-password-confirm" name="accountPasswordConfirm" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div>' +
      (needsAdminProof ? '<div><label class="field-label" for="admin-password">Separate administrator password (at least 12 characters)</label><input class="field" id="admin-password" name="adminPassword" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div><div><label class="field-label" for="admin-password-confirm">Confirm administrator password</label><input class="field" id="admin-password-confirm" name="adminPasswordConfirm" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div>' : '') +
      '<p id="account-error" class="account-error" role="alert" aria-live="polite"></p>' +
      '<button class="btn-primary" type="submit">Create account</button></form>' +
      '<p class="access-footnote">New accounts are registered as students by default. Administrator access is assigned only by the server.</p>'
    );
    selectedAvatar = 'knight';
    var form = document.getElementById('account-registration');
    form.addEventListener('click', function (event) {
      var button = event.target.closest('[data-avatar]');
      if (!button) return;
      selectedAvatar = button.getAttribute('data-avatar');
      Array.prototype.forEach.call(form.querySelectorAll('[data-avatar]'), function (item) {
        item.setAttribute('aria-pressed', item === button ? 'true' : 'false');
      });
    });
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var displayName = String(form.elements.displayName.value || '').trim();
      var bootstrapCode = form.elements.bootstrapCode ? String(form.elements.bootstrapCode.value || '') : '';
      var accountPassword = String(form.elements.accountPassword.value || '');
      var accountPasswordConfirm = String(form.elements.accountPasswordConfirm.value || '');
      var adminPassword = form.elements.adminPassword ? String(form.elements.adminPassword.value || '') : '';
      var adminPasswordConfirm = form.elements.adminPasswordConfirm ? String(form.elements.adminPasswordConfirm.value || '') : '';
      if (displayName.length < 2 || displayName.length > 32) { showError('Display names must contain 2–32 characters.'); return; }
      if (accountPassword.length < 12 || accountPassword.length > 128 || accountPassword !== accountPasswordConfirm) { showError('Use a password of at least 12 characters and confirm it correctly.'); return; }
      if (needsAdminProof && (adminPassword.length < 12 || adminPassword.length > 128 || adminPassword !== adminPasswordConfirm || adminPassword === accountPassword)) { showError('Create a separate administrator password of at least 12 characters and confirm it. It must differ from your account password.'); return; }
      var button = form.querySelector('button[type=submit]');
      button.disabled = true; button.textContent = 'Creating account…';
      submitIdentity({displayName:displayName, avatarId:selectedAvatar, bootstrapCode:bootstrapCode, accountPassword:accountPassword, accountPasswordConfirm:accountPasswordConfirm, adminPassword:adminPassword, adminPasswordConfirm:adminPasswordConfirm})
        .finally(function () { if (button.isConnected) { button.disabled = false; button.textContent = 'Create account'; } });
    });
  }
  function startPasswordRecovery() {
    recoveryState = null;
    showScreen(
      '<div class="access-brand"><img src="./icons/merdd-md-192.png" alt="M+D"><span><strong>merdd labs</strong><small>ACCOUNT RECOVERY</small></span></div>' +
      '<h1>Reset a Merdd password</h1><p class="muted access-copy">Verify the Google identity already linked to your Merdd account. The verification challenge expires after 10 minutes and can only be used once.</p>' +
      '<form id="merdd-recovery-form" class="account-register">' +
      '<div><label class="field-label" for="recovery-email">Linked Google account email</label><input class="field" id="recovery-email" type="email" autocomplete="username" required maxlength="254"></div>' +
      '<div><label class="field-label" for="recovery-type">Password to reset</label><select class="field" id="recovery-type"><option value="ACCOUNT">Merdd account password</option><option value="ADMINISTRATOR">Separate administrator password</option></select></div>' +
      '<div id="recovery-current-wrap" hidden><label class="field-label" for="recovery-current">Current Merdd account password (required for administrator reset)</label><input class="field" id="recovery-current" type="password" autocomplete="current-password" maxlength="128"></div>' +
      '<div><label class="field-label" for="recovery-new">New password</label><input class="field" id="recovery-new" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></div>' +
      '<div><label class="field-label" for="recovery-confirm">Confirm new password</label><input class="field" id="recovery-confirm" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></div>' +
      '<p id="recovery-error" class="account-error" role="alert" aria-live="polite"></p><button class="btn-primary" id="recovery-continue" type="submit">Continue to Google verification</button>' +
      '<button class="profile-logout" id="recovery-cancel" type="button">Back to sign in</button></form>' +
      '<div id="recovery-google-slot" class="account-google-slot"></div>'
    );
    var form = document.getElementById('merdd-recovery-form');
    var type = document.getElementById('recovery-type');
    var currentWrap = document.getElementById('recovery-current-wrap');
    type.addEventListener('change', function () { currentWrap.hidden = type.value !== 'ADMINISTRATOR'; });
    document.getElementById('recovery-cancel').addEventListener('click', function () { recoveryState = null; showLogin(''); });
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var email = String(document.getElementById('recovery-email').value || '').trim();
      var newPassword = String(document.getElementById('recovery-new').value || '');
      var confirmPassword = String(document.getElementById('recovery-confirm').value || '');
      var credentialType = type.value;
      var currentAccountPassword = String(document.getElementById('recovery-current').value || '');
      var errorNode = document.getElementById('recovery-error');
      var button = document.getElementById('recovery-continue');
      if (newPassword.length < 12 || newPassword.length > 128 || newPassword !== confirmPassword) {
        errorNode.textContent = 'Use a password of at least 12 characters and confirm it correctly.'; return;
      }
      if (credentialType === 'ADMINISTRATOR' && (!currentAccountPassword || currentAccountPassword.length > 128)) {
        errorNode.textContent = 'Your current Merdd account password is required for an administrator password reset.'; return;
      }
      button.disabled = true; button.textContent = 'Creating secure challenge…';
      try {
        var challengeResponse = await window.fetch(endpoint + '/api/auth/recovery-challenge', {
          method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
          headers:{'Content-Type':'application/json'}, body:JSON.stringify({email:email})
        });
        var challenge = null; try { challenge = await challengeResponse.json(); } catch (error) {}
        if (!challengeResponse.ok || !challenge || !challenge.nonce) throw new Error(challenge && challenge.error || 'recovery_unavailable');
        recoveryState = {nonce:challenge.nonce,newPassword:newPassword,confirmPassword:confirmPassword,
          credentialType:credentialType,currentAccountPassword:currentAccountPassword};
        errorNode.textContent = 'Now verify the same Google account that is linked to this Merdd account.';
        button.hidden = true;
        if (!window.google || !window.google.accounts || !window.google.accounts.id) throw new Error('google_unavailable');
        window.google.accounts.id.initialize({
          client_id:clientId, nonce:challenge.nonce, auto_select:false, cancel_on_tap_outside:true,
          callback:async function (response) {
            if (!response || !response.credential || !recoveryState) { errorNode.textContent = 'Google verification did not complete.'; return; }
            var state = recoveryState;
            errorNode.textContent = 'Verifying identity and updating credentials…';
            try {
              var resetResponse = await window.fetch(endpoint + '/api/auth/reset-password', {
                method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
                headers:{'Content-Type':'application/json'},
                body:JSON.stringify({idToken:response.credential,nonce:state.nonce,credentialType:state.credentialType,
                  newPassword:state.newPassword,confirmPassword:state.confirmPassword,currentAccountPassword:state.currentAccountPassword})
              });
              var reset = null; try { reset = await resetResponse.json(); } catch (error) {}
              if (!resetResponse.ok) throw new Error(reset && reset.error || 'password_reset_failed');
              recoveryState = null;
              showLogin('Password updated. All existing sessions were revoked. Sign in again with your new password.');
            } catch (error) {
              errorNode.textContent = error.message === 'current_account_password_required' ? 'The current Merdd account password is incorrect.' :
                error.message === 'administrator_required' ? 'This Google account does not have administrator access.' :
                error.message === 'recovery_challenge_expired' || error.message === 'recovery_challenge_already_used' ? 'This recovery challenge expired or was already used. Start again.' :
                'Password reset failed. Check your details and start a new recovery attempt.';
              recoveryState = null; button.hidden = false; button.disabled = false; button.textContent = 'Continue to Google verification';
            }
          }
        });
        var slot = document.getElementById('recovery-google-slot');
        slot.innerHTML = '';
        window.google.accounts.id.renderButton(slot,{type:'standard',theme:'filled_blue',size:'large',shape:'pill',text:'continue_with',width:280});
      } catch (error) {
        errorNode.textContent = error.message === 'google_unavailable' ? 'Google verification is unavailable. Check your connection and try again.' :
          'Could not start recovery. Check the email and try again.';
        button.disabled = false; button.textContent = 'Continue to Google verification';
      }
    });
  }

  function showLogin(message) {
    showScreen(
      '<div class="access-brand"><img src="./icons/merdd-md-192.png" alt="M+D"><span><strong>merdd labs</strong><small>SECURE SCHOOL WORKSPACE</small></span></div>' +
      '<p class="eyebrow">GOOGLE ACCOUNT</p><h1>Sign in to Merdd</h1>' +
      '<p class="muted access-copy">The access passcode is correct. Now sign in with your Google account.</p>' +
      '<div id="google-signin-slot" class="account-google-slot"></div>' +
      '<div class="account-register"><p class="eyebrow">OR USE YOUR MERDD PASSWORD</p><form id="merdd-password-login" class="account-register"><div><label class="field-label" for="merdd-login-email">Google account email</label><input class="field" id="merdd-login-email" type="email" autocomplete="username" required maxlength="254"></div><div><label class="field-label" for="merdd-login-password">Merdd account password</label><input class="field" id="merdd-login-password" type="password" autocomplete="current-password" required maxlength="128"></div><button class="btn-primary" type="submit">Sign in with password</button></form></div>' +
      '<button class="profile-logout" type="button" id="account-forgot-password">Forgot a Merdd password?</button>' +
      '<p id="account-error" class="account-error" role="alert" aria-live="polite">' + escapeHtml(message || '') + '</p>' +
      '<p class="access-footnote">Your Google identity is verified by Merdd’s server. Student accounts cannot grant themselves administrator access.</p>' +
      '<button class="profile-logout" type="button" id="account-lock">Lock and return to passcode</button>'
    );
    var lock = document.getElementById('account-lock');
    lock.addEventListener('click', function () { if (M.Access && M.Access.lock) M.Access.lock(); });
    document.getElementById('account-forgot-password').addEventListener('click', startPasswordRecovery);
    var passwordForm = document.getElementById('merdd-password-login');
    passwordForm.addEventListener('submit', function (event) {
      event.preventDefault();
      var email = String(document.getElementById('merdd-login-email').value || '').trim();
      var password = String(document.getElementById('merdd-login-password').value || '');
      var button = passwordForm.querySelector('button[type=submit]');
      button.disabled = true; button.textContent = 'Signing in…';
      window.fetch(endpoint + '/api/auth/password', {
        method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({email:email,password:password})
      }).then(async function (response) {
        var payload = null; try { payload = await response.json(); } catch (error) {}
        if (!response.ok) throw new Error(payload && payload.error || 'invalid_credentials');
        saveSession(payload);
      }).catch(function (error) {
        showError(error.message === 'rate_limited' ? 'Too many attempts. Wait before trying again.' : 'Email or password is incorrect.');
      }).finally(function () { if (button.isConnected) { button.disabled = false; button.textContent = 'Sign in with password'; } });
    });
    if (!clientId) { showError('Google sign-in is not available in this version of Merdd. Contact the administrator.'); return; }
    loadGoogleIdentity();
  }
  function loadGoogleIdentity() {
    if (window.google && window.google.accounts && window.google.accounts.id) { initializeGoogle(); return; }
    var script = document.querySelector('script[data-merdd-google-identity]');
    if (!script) {
      script = document.createElement('script');
      script.src = 'https://accounts.google.com/gsi/client';
      script.async = true; script.defer = true; script.dataset.merddGoogleIdentity = 'true';
      script.onload = initializeGoogle;
      script.onerror = function () { showError('Google sign-in could not load. Check your connection and try again.'); };
      document.head.appendChild(script);
    } else {
      script.addEventListener('load', initializeGoogle, {once:true});
    }
  }
  function initializeGoogle() {
    if (!window.google || !window.google.accounts || !window.google.accounts.id) return;
    nonce = makeNonce();
    window.google.accounts.id.initialize({
      client_id:clientId, nonce:nonce, auto_select:false, cancel_on_tap_outside:true,
      callback:function (response) {
        if (!response || !response.credential) { showError('Google did not return a valid sign-in credential.'); return; }
        pendingCredential = response.credential;
        showError('Verifying your Google account…');
        submitIdentity(null);
      }
    });
    var slot = document.getElementById('google-signin-slot');
    if (slot) {
      slot.innerHTML = '';
      window.google.accounts.id.renderButton(slot, {type:'standard',theme:'filled_blue',size:'large',shape:'pill',text:'continue_with',width:280});
    }
  }
  function api(path, options) {
    var adminRequest = path.indexOf('/api/admin/') === 0 || path === '/api/records';
    if (adminRequest && (!adminToken || Date.now() >= adminTokenExpiresAt)) {
      adminToken = ''; adminTokenExpiresAt = 0;
      var panel = document.getElementById('merdd-admin-screen'); if (panel) panel.remove();
      showAdminAuthenticationDialog();
      return Promise.reject(new Error('administrator_reauthentication_required'));
    }
    var token = adminRequest ? adminToken : storageRead(TOKEN_KEY);
    var opts = options || {};
    opts.headers = Object.assign({'Authorization':'Bearer ' + token}, opts.headers || {});
    return window.fetch(endpoint + path, opts).then(async function (response) {
      var payload = null; try { payload = await response.json(); } catch (error) {}
      if (!response.ok) throw new Error(payload && payload.error || 'request_failed');
      return payload || {};
    });
  }
  function avatarMarkup(user, small) {
    if (user && user.avatarData) return '<img class="' + (small ? 'account-admin-avatar' : 'account-admin-avatar') + '" src="' + escapeHtml(user.avatarData) + '" alt="">';
    var index = avatars.findIndex(function (item) { return item[0] === (user && user.avatarId); });
    if (index < 0) index = 0;
    var x = [0,33.333,66.666,100][index % 4], y = [0,25,50,75,100][Math.floor(index / 4)];
    return '<span class="account-admin-avatar" style="display:block;background-image:url(./avatars/avatar-symbol-sheet.webp);background-size:400% 500%;background-position:' + x + '% ' + y + '%"></span>';
  }
  function mountAdminButton() {
    if (!activeUser || activeUser.role !== 'ADMINISTRATOR') return;
    // A restored session can mount the admin control without showing an account screen first.
    // Install its sizing rules before inserting the uploaded image into the top bar.
    addStyles();
    var topbar = document.querySelector('.topbar');
    if (!topbar || document.getElementById('merdd-admin-open')) return;
    var button = document.createElement('button');
    button.type = 'button'; button.id = 'merdd-admin-open'; button.className = 'account-admin-open';
    button.innerHTML = avatarMarkup(activeUser, true) + '<span>Admin</span>';
    button.addEventListener('click', showAdminPanel);
    topbar.appendChild(button);
  }
  function showAdminAuthenticationDialog() {
    var existing = document.getElementById('merdd-admin-auth-screen');
    if (existing) existing.remove();
    var screen = document.createElement('section');
    screen.id = 'merdd-admin-auth-screen';
    screen.className = 'access-screen account-screen';
    screen.setAttribute('role','dialog'); screen.setAttribute('aria-modal','true');
    screen.innerHTML = '<div class="access-card account-admin-panel">' +
      '<p class="eyebrow">ADMINISTRATOR SECURITY CHECK</p><h1 id="admin-auth-title">Verify administrator password</h1>' +
      '<p class="account-admin-note" id="admin-auth-description">Enter your separate administrator password. Verification lasts 10 minutes.</p>' +
      '<form id="admin-auth-form" class="account-register"><div><label class="field-label" for="admin-auth-password">Administrator password</label><input class="field" id="admin-auth-password" type="password" minlength="12" maxlength="128" autocomplete="current-password" required></div>' +
      '<p id="admin-auth-error" class="account-error" role="alert"></p><button class="btn-primary" id="admin-auth-submit" type="submit">Verify and continue</button>' +
      '<button class="profile-logout" id="admin-auth-cancel" type="button">Cancel</button></form></div>';
    document.body.appendChild(screen);
    var form = document.getElementById('admin-auth-form');
    var mode = 'verify';
    document.getElementById('admin-auth-cancel').addEventListener('click', function () { screen.remove(); });
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var errorNode = document.getElementById('admin-auth-error');
      var button = document.getElementById('admin-auth-submit');
      button.disabled = true; button.textContent = mode === 'verify' ? 'Verifying…' : 'Setting password…';
      try {
        if (mode === 'verify') {
          var password = String(document.getElementById('admin-auth-password').value || '');
          var response = await window.fetch(endpoint + '/api/admin/authenticate', {
            method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
            headers:{'Content-Type':'application/json','Authorization':'Bearer ' + storageRead(TOKEN_KEY)},
            body:JSON.stringify({password:password})
          });
          var payload = null; try { payload = await response.json(); } catch (error) {}
          if (response.status === 409 && payload && payload.error === 'administrator_password_not_set') {
            mode = 'enroll';
            document.getElementById('admin-auth-title').textContent = 'Create administrator password';
            document.getElementById('admin-auth-description').textContent = 'Your account has administrator access but no separate administrator password yet. Verify your Merdd account password, then create a distinct administrator password.';
            form.querySelector('div').outerHTML = '<div><label class="field-label" for="admin-account-password">Current Merdd account password</label><input class="field" id="admin-account-password" type="password" minlength="12" maxlength="128" autocomplete="current-password" required></div>' +
              '<div><label class="field-label" for="admin-auth-password">New administrator password</label><input class="field" id="admin-auth-password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div>' +
              '<div><label class="field-label" for="admin-auth-confirm">Confirm administrator password</label><input class="field" id="admin-auth-confirm" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></div>';
            button.textContent = 'Set password and continue'; button.disabled = false;
            return;
          }
          if (!response.ok) throw new Error(payload && payload.error || 'administrator_authentication_failed');
          adminToken = payload.token || '';
          adminTokenExpiresAt = Number(payload.expiresAt || 0) * 1000;
        } else {
          var accountPassword = String(document.getElementById('admin-account-password').value || '');
          var adminPassword = String(document.getElementById('admin-auth-password').value || '');
          var confirmPassword = String(document.getElementById('admin-auth-confirm').value || '');
          if (adminPassword.length < 12 || adminPassword.length > 128 || adminPassword !== confirmPassword || adminPassword === accountPassword) {
            throw new Error('invalid_administrator_password');
          }
          var enrollment = await window.fetch(endpoint + '/api/admin/enroll-password', {
            method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
            headers:{'Content-Type':'application/json','Authorization':'Bearer ' + storageRead(TOKEN_KEY)},
            body:JSON.stringify({accountPassword:accountPassword,adminPassword:adminPassword})
          });
          var enrollmentPayload = null; try { enrollmentPayload = await enrollment.json(); } catch (error) {}
          if (!enrollment.ok) throw new Error(enrollmentPayload && enrollmentPayload.error || 'administrator_password_enrollment_failed');
          var auth = await window.fetch(endpoint + '/api/admin/authenticate', {
            method:'POST', mode:'cors', credentials:'omit', cache:'no-store',
            headers:{'Content-Type':'application/json','Authorization':'Bearer ' + storageRead(TOKEN_KEY)},
            body:JSON.stringify({password:adminPassword})
          });
          var authPayload = null; try { authPayload = await auth.json(); } catch (error) {}
          if (!auth.ok) throw new Error(authPayload && authPayload.error || 'administrator_authentication_failed');
          adminToken = authPayload.token || '';
          adminTokenExpiresAt = Number(authPayload.expiresAt || 0) * 1000;
        }
        screen.remove();
        showAdminPanel();
      } catch (error) {
        errorNode.textContent = error.message === 'invalid_administrator_password'
          ? 'The administrator password must be at least 12 characters, match its confirmation, and differ from the account password.'
          : error.message === 'rate_limited' ? 'Too many attempts. Wait before trying again.' : 'Password verification failed. Check the details and try again.';
        button.disabled = false; button.textContent = mode === 'verify' ? 'Verify and continue' : 'Set password and continue';
      }
    });
  }

  function showAdminPanel() {
    if (!activeUser || activeUser.role !== 'ADMINISTRATOR') return;
    if (!adminToken || Date.now() >= adminTokenExpiresAt) {
      adminToken = ''; adminTokenExpiresAt = 0;
      showAdminAuthenticationDialog();
      return;
    }
    addStyles();
    var old = document.getElementById('merdd-admin-screen'); if (old) old.remove();
    var screen = document.createElement('section');
    screen.id = 'merdd-admin-screen'; screen.className = 'access-screen account-screen';
    screen.setAttribute('role','dialog'); screen.setAttribute('aria-modal','true');
    screen.innerHTML = '<div class="access-card account-admin-panel">' +
      '<button type="button" class="account-admin-close" id="merdd-admin-close" aria-label="Close administration">×</button>' +
      '<p class="eyebrow">MERDD CONTROL</p><h1>Administration</h1>' +
      '<p class="account-admin-note">Manage registered accounts. Deleting an account and banning its verified Google email and account ID prevents that identity from registering again.</p>' +
      '<div class="account-admin-toolbar"><button type="button" id="merdd-admin-refresh">Refresh accounts</button><button type="button" id="merdd-admin-upload">Upload my profile picture</button><button type="button" id="merdd-admin-remove-avatar" class="account-admin-danger">Remove picture</button><input class="account-admin-file" id="merdd-admin-file" type="file" accept="image/png,image/jpeg,image/webp"></div>' +
      '<form id="merdd-admin-block-form" class="account-admin-toolbar"><input id="merdd-admin-block-email" type="email" autocomplete="off" required maxlength="254" placeholder="Google email to block" aria-label="Google email to block"><button type="submit" class="account-admin-danger">Block email</button></form>' +
      '<p id="merdd-admin-error" class="account-error" role="alert"></p><h2>Registered accounts</h2><div id="merdd-admin-users" class="account-admin-list">Loading accounts…</div>' +
      '<h2 style="margin-top:24px">Published papers</h2><div id="merdd-admin-papers" class="account-admin-list">Loading published papers…</div>' +
      '<h2 style="margin-top:24px">Blocked identities</h2><div id="merdd-admin-blocked" class="account-admin-list">Loading blocked identities…</div>' +
      '<h2 style="margin-top:24px">Recent audit activity</h2><div id="merdd-admin-audit" class="account-admin-list">Loading audit log…</div>' +
      '<p class="account-admin-note">The owner account cannot be deleted. Removing an administrator is blocked if it would leave Merdd without an active administrator. Deletion and bans are recorded in the audit log.</p>' +
      '</div>';
    document.body.appendChild(screen);
    document.getElementById('merdd-admin-close').addEventListener('click', function () { adminToken = ''; adminTokenExpiresAt = 0; screen.remove(); });
    document.getElementById('merdd-admin-refresh').addEventListener('click', loadAdminData);
    document.getElementById('merdd-admin-upload').addEventListener('click', function () { document.getElementById('merdd-admin-file').click(); });
    var removeAvatarButton = document.getElementById('merdd-admin-remove-avatar');
    removeAvatarButton.disabled = !activeUser.avatarData;
    removeAvatarButton.addEventListener('click', handleAdminImageRemove);
    document.getElementById('merdd-admin-file').addEventListener('change', handleAdminImageUpload);
    document.getElementById('merdd-admin-block-form').addEventListener('submit', handleBlockEmail);
    loadAdminData();
  }
  function adminError(message) {
    var node = document.getElementById('merdd-admin-error'); if (node) node.textContent = message || '';
  }
  function avatarSelect(user) {
    return '<select class="account-admin-avatar-select" data-admin-avatar="' + escapeHtml(user.id) + '" aria-label="Change avatar for ' + escapeHtml(user.displayName) + '">' +
      avatars.map(function (item) { return '<option value="' + item[0] + '"' + (item[0] === user.avatarId ? ' selected' : '') + '>' + item[1] + '</option>'; }).join('') +
      '</select>';
  }
  function loadAdminData() {
    var usersNode = document.getElementById('merdd-admin-users');
    var blockedNode = document.getElementById('merdd-admin-blocked');
    var auditNode = document.getElementById('merdd-admin-audit');
    if (!usersNode || !blockedNode || !auditNode) return;
    usersNode.textContent = 'Loading accounts…'; blockedNode.textContent = 'Loading blocked identities…'; auditNode.textContent = 'Loading audit log…';
    Promise.all([api('/api/admin/users'),api('/api/admin/blocked'),api('/api/admin/audit')]).then(function (results) {
      var users = results[0].users || [], blocked = results[1].blocked || [], audit = results[2].entries || [];
      usersNode.innerHTML = users.map(function (user) {
        var protectedOwner = user.isOwner;
        return '<article class="account-admin-user">' + avatarMarkup(user,true) +
          '<div class="account-admin-user-main"><strong>' + escapeHtml(user.displayName) + '</strong><small>' + escapeHtml(user.email) + '</small><div class="account-admin-status">' + escapeHtml(user.role) + ' · ' + escapeHtml(user.state) + (user.state === 'SUSPENDED' && user.suspendedUntil ? ' · until ' + new Date(user.suspendedUntil).toLocaleString() : '') + (protectedOwner ? ' · OWNER' : '') + '</div></div>' +
          '<div class="account-admin-user-actions">' +
          (!protectedOwner ? avatarSelect(user) : '') +
          (user.id !== activeUser.id && !protectedOwner ? '<button type="button" data-admin-delete="' + escapeHtml(user.id) + '" class="account-admin-danger">Ban account</button>' : '') +
          (user.id !== activeUser.id && !protectedOwner && user.state === 'ACTIVE' ? '<button type="button" data-admin-suspend="' + escapeHtml(user.id) + '">Suspend</button>' : '') +
          (user.id !== activeUser.id && !protectedOwner && user.state === 'SUSPENDED' ? '<button type="button" data-admin-restore="' + escapeHtml(user.id) + '">Restore</button>' : '') +
          (user.id !== activeUser.id && !protectedOwner && user.role === 'STUDENT' ? '<button type="button" data-admin-promote="' + escapeHtml(user.id) + '">Promote</button>' : '') +
          (user.id !== activeUser.id && !protectedOwner && user.role === 'ADMINISTRATOR' ? '<button type="button" data-admin-revoke="' + escapeHtml(user.id) + '">Revoke admin</button>' : '') +
          '</div></article>';
      }).join('') || '<p class="account-admin-note">No accounts found.</p>';
      loadAdminPapers();
      blockedNode.innerHTML = blocked.map(function (entry) {
        return '<article class="account-admin-user"><div class="account-admin-user-main"><strong>' + escapeHtml(entry.email) + '</strong><small>' + escapeHtml(entry.reason || 'Access revoked') + '</small><div class="account-admin-status">Blocked · ' + new Date(entry.createdAt).toLocaleString() + '</div></div></article>';
      }).join('') || '<p class="account-admin-note">No blocked identities.</p>';
      auditNode.innerHTML = audit.slice(0,30).map(function (entry) {
        return '<article class="account-admin-user"><div class="account-admin-user-main"><strong>' + escapeHtml(entry.action) + '</strong><small>' + escapeHtml(entry.resourceType + ' · ' + entry.resourceId) + '</small><div class="account-admin-status">' + new Date(entry.createdAt).toLocaleString() + '</div></div></article>';
      }).join('') || '<p class="account-admin-note">No audit events yet.</p>';
    }).catch(function (error) {
      usersNode.textContent = 'Could not load accounts.'; blockedNode.textContent = 'Could not load blocked identities.'; auditNode.textContent = 'Could not load audit log.';
      adminError(error.message === 'administrator_required' ? 'Administrator access is no longer active. Sign in again.' : 'Unable to load administration data. Check your connection.');
    });
  }
  function loadAdminPapers() {
    var node = document.getElementById('merdd-admin-papers');
    if (!node) return;
    node.textContent = 'Loading published papers…';
    api('/api/records').then(function (payload) {
      var records = Array.isArray(payload.records) ? payload.records : [];
      var papers = records.filter(function (entry) {
        var record = entry && entry.record, data = record && record.data;
        if (!record || record.kind !== 'research' || !data || record.deleted) return false;
        var publication = data.publication || {};
        var status = String(publication.status || data.status || '').toLowerCase();
        return status === 'published' || publication.published === true || data.published === true || !!(publication.publishedAt || data.publishedAt);
      });
      node.innerHTML = papers.map(function (entry) {
        var record = entry.record, data = record.data || {};
        var title = String(data.title || 'Untitled paper');
        var author = String(data.author || (data.publication && data.publication.author) || 'Unknown author');
        return '<article class="account-admin-user"><div class="account-admin-user-main"><strong>' + escapeHtml(title) + '</strong><small>By ' + escapeHtml(author) + '</small></div><div class="account-admin-user-actions"><button type="button" class="account-admin-danger" data-admin-paper-delete="' + escapeHtml(record.id) + '" data-admin-paper-revision="' + Number(entry.revision || 0) + '">Delete paper</button></div></article>';
      }).join('') || '<p class="account-admin-note">No published papers found.</p>';
    }).catch(function () {
      node.textContent = 'Could not load published papers.';
    });
  }
  function handleAdminPaperClick(event) {
    var button = event.target.closest('[data-admin-paper-delete]');
    if (!button) return;
    var id = button.getAttribute('data-admin-paper-delete');
    var revision = Number(button.getAttribute('data-admin-paper-revision'));
    if (!id || !Number.isSafeInteger(revision) || revision < 0) {
      adminError('This paper could not be identified. Refresh the list and try again.');
      return;
    }
    if (!window.confirm('Permanently delete this published paper from Merdd?')) return;
    button.disabled = true;
    api('/api/records', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({kind:'research',id:id,deleted:true,baseRevision:revision})})
      .then(function () { adminError('Published paper deleted.'); loadAdminPapers(); })
      .catch(function (error) {
        var messages = {administrator_required:'Administrator permission was not accepted. Sign in again.',revision_conflict:'This paper changed. Refresh the list and try again.',record_owner_required:'Administrator deletion was rejected by the server.'};
        adminError(messages[error.message] || 'The paper could not be deleted. Refresh and try again.');
        button.disabled = false;
      });
  }
  function handleBlockEmail(event) {
    event.preventDefault();
    var form = event.currentTarget;
    var input = document.getElementById('merdd-admin-block-email');
    var email = String(input && input.value || '').trim().toLowerCase();
    if (!email || !window.confirm('Block ' + email + ' from registering for Merdd?')) return;
    var button = form.querySelector('button[type=submit]'); button.disabled = true;
    api('/api/admin/block-email',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:email,reason:'Blocked by administrator before registration'})})
      .then(function () { input.value = ''; adminError('Google email blocked. It cannot register with this verified email.'); loadAdminData(); })
      .catch(function (error) {
        var messages = {account_exists_use_delete_and_ban:'This email already has an account. Use Delete + ban in the account list.',owner_account_protected:'The owner email cannot be blocked.',invalid_email:'Enter a valid Google email address.'};
        adminError(messages[error.message] || 'Could not block this email. Refresh and try again.');
      }).finally(function () { if (button.isConnected) button.disabled = false; });
  }
  function handleAdminAvatarChange(event) {
    var select = event.target.closest('[data-admin-avatar]');
    if (!select) return;
    var targetUserId = select.getAttribute('data-admin-avatar');
    var avatarId = select.value;
    select.disabled = true;
    api('/api/admin/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'CHANGE_AVATAR',targetUserId:targetUserId,avatarId:avatarId})})
      .then(function () { adminError('Account avatar updated.'); loadAdminData(); })
      .catch(function () { adminError('The avatar could not be updated. Refresh and try again.'); select.disabled = false; });
  }
  function handleAdminPanelClick(event) {
    var actionButton = event.target.closest('[data-admin-delete],[data-admin-suspend],[data-admin-restore],[data-admin-promote],[data-admin-revoke]');
    if (!actionButton) return;
    var id = actionButton.getAttribute('data-admin-delete') || actionButton.getAttribute('data-admin-suspend') ||
      actionButton.getAttribute('data-admin-restore') || actionButton.getAttribute('data-admin-promote') || actionButton.getAttribute('data-admin-revoke');
    var action = actionButton.hasAttribute('data-admin-delete') ? 'DELETE_AND_BAN' :
      actionButton.hasAttribute('data-admin-suspend') ? 'SUSPEND_ACCOUNT' :
      actionButton.hasAttribute('data-admin-restore') ? 'RESTORE_ACCOUNT' :
      actionButton.hasAttribute('data-admin-promote') ? 'PROMOTE_ADMIN' : 'REVOKE_ADMIN';
    var durationHours = 0;
    if (action === 'SUSPEND_ACCOUNT') {
      var entered = window.prompt('Suspend this account for how many hours? Enter a whole number from 1 to 8760 (up to one year).', '24');
      if (entered === null) return;
      durationHours = Number(String(entered).trim());
      if (!Number.isInteger(durationHours) || durationHours < 1 || durationHours > 8760) {
        adminError('Enter a whole number of hours from 1 to 8760.');
        return;
      }
    }
    var message = action === 'DELETE_AND_BAN'
      ? 'Ban this account permanently? The account will be deleted and its verified Google identity will be blocked from registering again.'
      : action === 'SUSPEND_ACCOUNT'
        ? 'Suspend this account for ' + durationHours + ' hour(s)? Access will return automatically when the time expires.'
        : action.replace(/_/g,' ').toLowerCase() + ' this account?';
    if (!window.confirm(message)) return;
    actionButton.disabled = true;
    api('/api/admin/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:action,targetUserId:id,reason:'Removed by Merdd administrator',durationHours:durationHours})})
      .then(function () { adminError(action === 'DELETE_AND_BAN' ? 'Account banned and deleted.' : action === 'SUSPEND_ACCOUNT' ? 'Account suspended. Access will return automatically when the period ends.' : 'Account updated.'); loadAdminData(); })
      .catch(function (error) { adminError(error.message === 'last_active_administrator' ? 'This is the last active administrator and cannot be removed.' : error.message === 'owner_account_protected' ? 'The owner account is protected.' : 'The account action failed. Refresh and try again.'); actionButton.disabled = false; });
  }
  function handleAdminImageRemove() {
    if (!activeUser || !activeUser.avatarData) return;
    if (!window.confirm('Remove your uploaded profile picture and restore your selected preset avatar?')) return;
    var button = document.getElementById('merdd-admin-remove-avatar');
    if (button) button.disabled = true;
    api('/api/admin/avatar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatarData:''})})
      .then(function (result) {
        activeUser = result.user; storageWrite(USER_KEY,JSON.stringify(activeUser));
        var adminButton = document.getElementById('merdd-admin-open');
        if (adminButton) adminButton.innerHTML = avatarMarkup(activeUser,true) + '<span>Admin</span>';
        adminError('Uploaded picture removed. Your preset avatar is restored.');
        if (button) button.disabled = true;
      }).catch(function (error) {
        var reason = error && error.message ? error.message : 'request_failed';
        adminError(reason === 'administrator_reauthentication_required' ? 'Administrator session expired. Sign in again and retry.' :
          reason === 'administrator_required' ? 'Administrator permission was not accepted. Sign in again and retry.' :
          reason === 'invalid_avatar_image' ? 'Merdd could not remove the picture right now. Try again in a moment.' :
          'Merdd could not remove the picture. Check your connection and try again.');
        if (button) button.disabled = false;
      });
  }
  function handleAdminImageUpload(event) {
    var file = event.target.files && event.target.files[0]; event.target.value = '';
    if (!file) return;
    if (!/^image\/(png|jpeg|webp)$/.test(file.type) || file.size > 8 * 1024 * 1024) { adminError('Choose a PNG, JPEG or WebP image under 8 MB.'); return; }
    var reader = new FileReader();
    reader.onerror = function () { adminError('The selected image could not be read.'); };
    reader.onload = function () {
      var image = new Image();
      image.onerror = function () { adminError('The selected image is not a valid picture.'); };
      image.onload = function () {
        var side = Math.min(image.naturalWidth,image.naturalHeight);
        var sx = Math.floor((image.naturalWidth-side)/2), sy = Math.floor((image.naturalHeight-side)/2);
        var canvas = document.createElement('canvas'); canvas.width = 512; canvas.height = 512;
        var context = canvas.getContext('2d');
        if (!context) { adminError('Image processing is unavailable on this device.'); return; }
        context.imageSmoothingEnabled = true; context.imageSmoothingQuality = 'high';
        context.drawImage(image,sx,sy,side,side,0,0,512,512);
        var avatarData = canvas.toDataURL('image/webp',0.9);
        if (avatarData.length > 500 * 1024) { adminError('This image is too large after processing. Choose another image.'); return; }
        api('/api/admin/avatar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatarData:avatarData})})
          .then(function (result) {
            activeUser = result.user; storageWrite(USER_KEY,JSON.stringify(activeUser));
            var button = document.getElementById('merdd-admin-open');
            if (button) button.innerHTML = avatarMarkup(activeUser,true) + '<span>Admin</span>';
            var removeButton = document.getElementById('merdd-admin-remove-avatar');
            if (removeButton) removeButton.disabled = false;
            adminError('Your picture has been saved and fitted to the circular profile image.');
          }).catch(function () { adminError('The profile picture could not be saved. Check your connection and try again.'); });
      };
      image.src = reader.result;
    };
    reader.readAsDataURL(file);
  }
  function start(onReady) {
    callback = typeof onReady === 'function' ? onReady : null;
    if (!endpoint || !clientId) { showLogin('Account sign-in is not configured. The workspace remains locked.'); return false; }
    var token = storageRead(TOKEN_KEY);
    if (token && navigator.onLine) {
      window.fetch(endpoint + '/api/session', {method:'GET',mode:'cors',credentials:'omit',cache:'no-store',headers:{Authorization:'Bearer ' + token}})
        .then(async function (response) {
          var payload = null; try { payload = await response.json(); } catch (error) {}
          if (response.ok && payload && payload.ok && payload.user) {
            activeUser = payload.user;
            storageWrite(USER_KEY, JSON.stringify(activeUser));
            mountAdminButton();
            if (M.Access && M.Access.setIdentitySession) M.Access.setIdentitySession(token, activeUser);
            if (callback) callback(activeUser);
          } else {
            storageClear();
            showLogin('Your account session expired. Sign in again.');
          }
        }).catch(function () { showLogin('Account verification is unavailable. Reconnect to continue.'); });
      return true;
    }
    showLogin('');
    return true;
  }
  function current() {
    if (activeUser) return activeUser;
    try { activeUser = JSON.parse(storageRead(USER_KEY) || 'null'); } catch (error) { activeUser = null; }
    return activeUser;
  }
  function clear() { activeUser = null; pendingCredential = ''; nonce = ''; storageClear(); var button=document.getElementById('merdd-admin-open'); if(button)button.remove(); }
  document.addEventListener('click',handleAdminPanelClick);
  document.addEventListener('click',handleAdminPaperClick);
  document.addEventListener('change',handleAdminAvatarChange);
  M.Account = {start:start, current:current, clear:clear, avatars:avatars.slice(), showAdminPanel:showAdminPanel};
}());
