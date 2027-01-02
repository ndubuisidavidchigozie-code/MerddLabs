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
  var selectedAvatar = 'knight';
  var activeUser = null;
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
    style.textContent = [
      '.account-screen{z-index:10002}.account-card{width:min(100%,560px);max-height:min(92dvh,900px);overflow:auto}',
      '.account-google-slot{display:flex;justify-content:center;min-height:48px;margin:24px 0 12px}',
      '.account-separator{display:flex;align-items:center;gap:12px;color:#8295ad;font-size:.72rem;margin:18px 0}',
      '.account-separator:before,.account-separator:after{content:"";height:1px;background:rgba(148,163,184,.2);flex:1}',
      '.account-register{display:grid;gap:14px;margin-top:18px}.account-register[hidden]{display:none}',
      '.account-avatar-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}',
      '.account-avatar-option{display:grid;gap:5px;justify-items:center;padding:7px 3px;border:1px solid rgba(125,211,252,.17);border-radius:12px;background:rgba(255,255,255,.035);color:#cbd5e1;font-size:.65rem;cursor:pointer}',
      '.account-avatar-option[aria-pressed=true]{border-color:#3b82f6;background:rgba(59,130,246,.18);box-shadow:0 0 0 1px rgba(59,130,246,.28)}',
      '.account-avatar-art{width:42px;height:42px;border-radius:11px;background-image:url("./avatars/avatar-symbol-sheet.webp");background-size:400% 500%;background-repeat:no-repeat;background-color:#0a0e17}',
      '.account-error{color:#fca5a5;font-size:.82rem;min-height:1.2em}.account-email{font-size:.82rem;color:#9bb0c9;overflow-wrap:anywhere}',
      '.account-actions{display:flex;gap:10px;align-items:center}.account-actions>*{flex:1}',
      '@media(max-width:390px){.account-avatar-grid{gap:5px}.account-avatar-option{font-size:.58rem}.account-avatar-art{width:36px;height:36px}}'
    ].join('');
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
      showError('The account service returned an incomplete session. Please try again.');
      return false;
    }
    if (!storageWrite(TOKEN_KEY, payload.token) || !storageWrite(USER_KEY, JSON.stringify(payload.user))) {
      storageClear();
      showError('This browser could not save your account session. Enable site storage and try again.');
      return false;
    }
    activeUser = payload.user;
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
      bootstrapCode:profile && profile.bootstrapCode || ''
    }).then(function (result) {
      if (result.response.status === 428 && result.payload && result.payload.error === 'registration_required') {
        showRegistration(result.payload.email, !!result.payload.requiresAdministratorVerification);
        return;
      }
      if (!result.response.ok) {
        var messages = {
          administrator_verification_required:'The administrator verification code is incorrect or not configured.',
          display_name_taken:'That display name is already in use. Choose another.',
          email_already_registered:'This email is already linked to another account. Contact an administrator.',
          account_not_found:'Account not found. Start registration again.'
        };
        showError(messages[result.payload && result.payload.error] || 'Sign-in failed. Check your connection and try again.');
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
      if (displayName.length < 2 || displayName.length > 32) { showError('Display names must contain 2–32 characters.'); return; }
      var button = form.querySelector('button[type=submit]');
      button.disabled = true; button.textContent = 'Creating account…';
      submitIdentity({displayName:displayName, avatarId:selectedAvatar, bootstrapCode:bootstrapCode})
        .finally(function () { if (button.isConnected) { button.disabled = false; button.textContent = 'Create account'; } });
    });
  }
  function showLogin(message) {
    showScreen(
      '<div class="access-brand"><img src="./icons/merdd-md-192.png" alt="M+D"><span><strong>merdd labs</strong><small>SECURE SCHOOL WORKSPACE</small></span></div>' +
      '<p class="eyebrow">GOOGLE ACCOUNT</p><h1>Sign in to Merdd</h1>' +
      '<p class="muted access-copy">The shared workspace passcode is accepted. Sign in with your Google account to open your own student or administrator account.</p>' +
      '<div id="google-signin-slot" class="account-google-slot"></div>' +
      '<p id="account-error" class="account-error" role="alert" aria-live="polite">' + escapeHtml(message || '') + '</p>' +
      '<p class="access-footnote">Your Google identity is verified by Merdd’s server. Student accounts cannot grant themselves administrator access.</p>' +
      '<button class="profile-logout" type="button" id="account-lock">Lock and return to passcode</button>'
    );
    var lock = document.getElementById('account-lock');
    lock.addEventListener('click', function () { if (M.Access && M.Access.lock) M.Access.lock(); });
    if (!clientId) { showError('Google sign-in is not configured on this release.'); return; }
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
      script.onerror = function () { showError('Google sign-in could not load. Check your connection.'); };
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
  function clear() { activeUser = null; pendingCredential = ''; nonce = ''; storageClear(); }
  M.Account = {start:start, current:current, clear:clear, avatars:avatars.slice()};
}());
