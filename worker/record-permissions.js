function header(request, name) {
  return request && request.headers && typeof request.headers.get === "function"
    ? String(request.headers.get(name) || "")
    : "";
}

function declaredOwners(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return [];
  return [data.ownerUserId, data.ownerAccountId, data.ownerProfile]
    .filter((value) => typeof value === "string" && value.trim())
    .map((value) => value.trim());
}

function verifiedDisplayName(request) {
  const encoded = header(request, "X-Merdd-User-Display-Name");
  if (!encoded) return "";
  let value = "";
  try { value = decodeURIComponent(encoded); } catch { return ""; }
  value = value.normalize("NFKC").trim();
  if (!value || value.length > 32 || /[\u0000-\u001f\u007f]/.test(value)) return "";
  return value;
}

/**
 * Bind shared research records to the authenticated Google account.
 * The caller must pass the existing stored record (if any) before serializing
 * and writing the new record. The display-name header is injected only by the
 * authenticated public Worker, never trusted from browser input.
 */
export function authorizeRecord(record, request, existingRecord) {
  if (!record || typeof record !== "object" || Array.isArray(record)) {
    return {ok:false, status:400, code:"invalid_record"};
  }

  const actorId = header(request, "X-Merdd-User-Id").trim();
  const actorRole = header(request, "X-Merdd-User-Role").trim();

  // Tombstones intentionally contain no data payload. Check their administrator
  // permission before applying the normal record-data validation.
  if (record.deleted === true) {
    return actorId && actorRole === "ADMINISTRATOR"
      ? {ok:true}
      : {ok:false, status:403, code:"administrator_required"};
  }

  if (record.kind !== "research" && record.kind !== "research-doc") return {ok:true};
  if (!actorId) return {ok:false, status:401, code:"authentication_required"};
  if (!record.data || typeof record.data !== "object" || Array.isArray(record.data)) {
    return {ok:false, status:400, code:"invalid_record"};
  }

  const data = record.data;
  const owners = declaredOwners(data);
  if (owners.some((owner) => owner !== actorId)) {
    return {ok:false, status:403, code:"record_owner_required"};
  }

  if (existingRecord) {
    const existingOwners = declaredOwners(existingRecord.data);
    if (!existingOwners.length) {
      return {ok:false, status:403, code:"record_owner_unverified"};
    }
    if (existingOwners.some((owner) => owner !== actorId)) {
      return {ok:false, status:403, code:"record_owner_required"};
    }

    // Content-addressed manuscript chunks are immutable. Verify ownership but
    // preserve their exact serialized bytes so safe retries remain idempotent.
    if (record.kind === "research-doc") return {ok:true};

    data.ownerUserId = actorId;
    data.ownerAccountId = actorId;
    data.ownerProfile = actorId;

    if (record.kind === "research") {
      const currentName = verifiedDisplayName(request);
      const oldAuthor = existingRecord.data && existingRecord.data.author;
      if (typeof oldAuthor === "string" && oldAuthor.trim()) data.author = oldAuthor;
      else if (currentName) data.author = currentName;

      const oldPublication = existingRecord.data && existingRecord.data.publication;
      if (data.publication && typeof data.publication === "object" && !Array.isArray(data.publication)) {
        if (oldPublication && typeof oldPublication.author === "string" && oldPublication.author.trim()) {
          data.publication.author = oldPublication.author;
        } else if (currentName) {
          data.publication.author = currentName;
        }
      }
    }
    return {ok:true};
  }

  const displayName = verifiedDisplayName(request);
  if (record.kind === "research" && !displayName) {
    return {ok:false, status:401, code:"account_identity_required"};
  }

  data.ownerUserId = actorId;
  data.ownerAccountId = actorId;
  data.ownerProfile = actorId;

  if (record.kind === "research") {
    data.author = displayName;
    if (data.publication && typeof data.publication === "object" && !Array.isArray(data.publication)) {
      data.publication.author = displayName;
    }
  }

  return {ok:true};
}
