from pathlib import Path
import sys

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = """  async webSocketMessage(socket, message) {
    // The live channel is server-to-client only. No browser message is trusted as a write.
    try {
      socket.close(1008, "Read-only live channel");
    } catch {
      // Ignore an already-closed connection.
    }
  }
"""
new = """  async webSocketMessage(socket, message) {
    // Read-only live channel: clients may request snapshots and send liveness pings, never record writes.
    try {
      const raw = typeof message === "string" ? message : new TextDecoder().decode(message);
      const payload = JSON.parse(raw);
      if (payload && payload.type === "ping") {
        socket.send(JSON.stringify({ type: "pong", serverTime: Date.now() }));
        return;
      }
      if (payload && payload.type === "hello") {
        // Read and emit the current snapshot synchronously in this Durable Object event.
        // This removes the gap between the initial HTTP snapshot and live subscription.
        const rows = this.ctx.storage.sql.exec(
          "SELECT kind, id, json, revision, updated_at FROM records WHERE kind NOT IN ('graph-session', 'geometry-board', 'board-object') ORDER BY kind, id",
        ).toArray();
        for (const row of rows) {
          socket.send(JSON.stringify({
            type: "record",
            kind: row.kind,
            id: row.id,
            record: JSON.parse(row.json),
            revision: Number(row.revision),
            updatedAt: Number(row.updated_at),
          }));
        }
        socket.send(JSON.stringify({ type: "ready", serverTime: Date.now() }));
        return;
      }
      socket.close(1008, "Unsupported live-channel message");
    } catch {
      try { socket.close(1008, "Invalid live-channel message"); } catch { /* Ignore an already-closed connection. */ }
    }
  }
"""
assert s.count(old) == 1, "WebSocket message handler did not match exactly"
s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("Patched Durable Object live snapshot handshake")
