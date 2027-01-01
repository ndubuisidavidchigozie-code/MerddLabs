from pathlib import Path
import sys

public = Path(sys.argv[1]).resolve()
research_path = public / "modules" / "research.js"
sync_path = public / "modules" / "sync.js"

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)

research = research_path.read_text(encoding="utf-8")
research = replace_once(
    research,
    "  function persistEditorNow() {",
    "  function persistEditorNow(options) {\n    options = options || {};",
    "research editor save options",
)
research = replace_once(
    research,
    """        if ((changedDoc || changedMetadata) && M.sync && typeof M.sync.enqueueResearch === 'function' && M.sync.getEndpoint && M.sync.getEndpoint()) {
          try { M.sync.enqueueResearch(snapshot, doc); }
          catch (syncError) { M.toast('The document is saved locally, but its shared sync could not be queued.'); }
        }""",
    """        if (!options.deferSync && (changedDoc || changedMetadata) && M.sync && typeof M.sync.enqueueResearch === 'function' && M.sync.getEndpoint && M.sync.getEndpoint()) {
          try { M.sync.enqueueResearch(snapshot, doc); }
          catch (syncError) { M.toast('The document is saved locally, but its shared sync could not be queued.'); }
        }""",
    "defer background sync while publishing",
)
research = replace_once(
    research,
    "saveLatest:persistEditorNow});",
    "saveLatest:function () { return persistEditorNow({deferSync:true}); }});",
    "publish saves final document before queueing",
)
research_path.write_text(research, encoding="utf-8")

sync = sync_path.read_text(encoding="utf-8")
sync = replace_once(
    sync,
    """        var remoteRevision = Number(record.revision || 0);
        var baseRevision = Number(pending.record.baseRevision);
        if (!Number.isSafeInteger(baseRevision) || remoteRevision > baseRevision) {
          var remoteEnvelope = {record:Object.assign({}, record), revision:remoteRevision, updatedAt:record.updatedAt || new Date().toISOString()};
          pending.blocked = true;
          pending.conflict = {remote:remoteEnvelope, reason:'revision_conflict', detectedAt:new Date().toISOString()};
          writeQueue(pendingQueue);
          upsertConflict(pending, remoteEnvelope, 'revision_conflict');
          setStatus('Conflict needs attention');
          return;
        }
        // The server still holds exactly the revision this local edit was based on.
        preservePendingLocalArticle = record.kind === 'research';""",
    """        if (record.kind === 'research') {
          // A client may receive its own accepted write over WebSocket before the POST acknowledgement.
          // Keep the newer local paper and let the authoritative POST response decide whether this is a real conflict.
          preservePendingLocalArticle = true;
        } else {
          var remoteRevision = Number(record.revision || 0);
          var baseRevision = Number(pending.record.baseRevision);
          if (!Number.isSafeInteger(baseRevision) || remoteRevision > baseRevision) {
            var remoteEnvelope = {record:Object.assign({}, record), revision:remoteRevision, updatedAt:record.updatedAt || new Date().toISOString()};
            pending.blocked = true;
            pending.conflict = {remote:remoteEnvelope, reason:'revision_conflict', detectedAt:new Date().toISOString()};
            writeQueue(pendingQueue);
            upsertConflict(pending, remoteEnvelope, 'revision_conflict');
            setStatus('Conflict needs attention');
            return;
          }
          preservePendingLocalArticle = false;
        }""",
    "defer research conflict detection to authoritative write response",
)
sync_path.write_text(sync, encoding="utf-8")
print("Research publish/sync race fix applied.")
