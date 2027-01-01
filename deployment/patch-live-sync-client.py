from pathlib import Path
import sys

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = """  var socket = null;
  var reconnectTimer = null;"""
new = """  var socket = null;
  var socketReady = false;
  var socketHandshakeTimer = null;
  var socketHeartbeatTimer = null;
  var socketLastPong = 0;
  var reconnectTimer = null;"""
assert s.count(old) == 1, "socket declarations did not match exactly"
s = s.replace(old, new, 1)
old = """  function openSocket() {
    var token = accessToken();
    if (!active || !endpoint || !token || !navigator.onLine || (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING))) return;
    try {
      var url = new URL(apiUrl('live'));
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      var currentSocket = new WebSocket(url.toString(), ['merdd-session', token]);
      socket = currentSocket;
      currentSocket.onopen = function () { if (!active || socket !== currentSocket) return; retryDelay = 1000; setStatus('Synced Live'); flush(); };
      currentSocket.onmessage = function (event) {
        try { var data = JSON.parse(event.data); if (data.type === 'record' && data.record) emitRecord(data); else if (data.kind && data.id) emitRecord(data); }
        catch (err) { /* Ignore malformed broadcast payloads. */ }
      };
      currentSocket.onclose = function (event) {
        if (socket === currentSocket) socket = null;
        if (!active) return;
        if (event && event.code === 4401) { accessExpired(); return; }
        setStatus(navigator.onLine ? 'Reconnecting to Lab...' : 'Saved on this device');
        scheduleReconnect();
      };
      currentSocket.onerror = function () { if (active) setStatus('Reconnecting to Lab...'); };
    } catch (err) { setStatus('Reconnecting to Lab...'); scheduleReconnect(); }
  }
"""
new = """  function clearSocketLivenessTimers() {
    if (socketHandshakeTimer) window.clearTimeout(socketHandshakeTimer);
    if (socketHeartbeatTimer) window.clearInterval(socketHeartbeatTimer);
    socketHandshakeTimer = null;
    socketHeartbeatTimer = null;
    socketReady = false;
    socketLastPong = 0;
  }
  function openSocket() {
    var token = accessToken();
    if (!active || !endpoint || !token || !navigator.onLine || (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING))) return;
    try {
      var url = new URL(apiUrl('live'));
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      var currentSocket = new WebSocket(url.toString(), ['merdd-session', token]);
      socket = currentSocket;
      socketReady = false;
      currentSocket.onopen = function () {
        if (!active || socket !== currentSocket) return;
        setStatus('Reconnecting to Lab...');
        socketHandshakeTimer = window.setTimeout(function () {
          if (socket === currentSocket && !socketReady) currentSocket.close(4000, 'Live handshake timeout');
        }, 10000);
        try { currentSocket.send(JSON.stringify({type: 'hello'})); }
        catch (err) { currentSocket.close(4000, 'Live handshake failed'); }
      };
      currentSocket.onmessage = function (event) {
        try {
          var data = JSON.parse(event.data);
          if (data.type === 'ready') {
            socketReady = true;
            if (socketHandshakeTimer) window.clearTimeout(socketHandshakeTimer);
            socketHandshakeTimer = null;
            retryDelay = 1000;
            socketLastPong = Date.now();
            setStatus('Synced Live');
            if (socketHeartbeatTimer) window.clearInterval(socketHeartbeatTimer);
            socketHeartbeatTimer = window.setInterval(function () {
              if (socket !== currentSocket || !socketReady || currentSocket.readyState !== WebSocket.OPEN) return;
              if (Date.now() - socketLastPong > 55000) { currentSocket.close(4000, 'Live heartbeat timeout'); return; }
              try { currentSocket.send(JSON.stringify({type: 'ping', at: Date.now()})); }
              catch (err) { currentSocket.close(4000, 'Live heartbeat failed'); }
            }, 20000);
            flush();
            return;
          }
          if (data.type === 'pong') { socketLastPong = Date.now(); return; }
          if (data.type === 'record' && data.record) emitRecord(data);
          else if (data.kind && data.id) emitRecord(data);
        } catch (err) { /* Ignore malformed broadcast payloads. */ }
      };
      currentSocket.onclose = function (event) {
        clearSocketLivenessTimers();
        if (socket === currentSocket) socket = null;
        if (!active) return;
        if (event && event.code === 4401) { accessExpired(); return; }
        setStatus(navigator.onLine ? 'Reconnecting to Lab...' : 'Saved on this device');
        scheduleReconnect();
      };
      currentSocket.onerror = function () { if (active) setStatus('Reconnecting to Lab...'); };
    } catch (err) { clearSocketLivenessTimers(); setStatus('Reconnecting to Lab...'); scheduleReconnect(); }
  }
"""
assert s.count(old) == 1, "openSocket block did not match exactly"
s = s.replace(old, new, 1)
s = s.replace("if (socket && socket.readyState === WebSocket.OPEN) setStatus('Synced Live');", "if (socketReady && socket && socket.readyState === WebSocket.OPEN) setStatus('Synced Live');")
old = """    clearTimers();
    if (socket) {
      var oldSocket = socket;"""
new = """    clearTimers();
    clearSocketLivenessTimers();
    if (socket) {
      var oldSocket = socket;"""
assert s.count(old) == 1, "stop cleanup block did not match exactly"
s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("Patched authenticated live handshake and heartbeat")
