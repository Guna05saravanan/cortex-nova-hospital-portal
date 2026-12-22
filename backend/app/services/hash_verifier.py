from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

GENESIS_HASH = "0" * 64


def canonical_json(obj: Any) -> str:
    """Serialize deterministically matching TypeScript canonicalJson() and edge_server/ledger.py."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_sha256_json(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def compute_block_hash_v2(
    *,
    encounter_id: str,
    timestamp: str,
    unit: str,
    clinician: str,
    title: str,
    transcript: str,
    payload_hash: str,
    previous_hash: str,
) -> str:
    """Compute SHA-256 v2 block hash matching localLedger.ts and edge_server/ledger.py."""
    encoded = canonical_json(
        [
            "v2",
            encounter_id,
            timestamp,
            unit,
            clinician,
            title,
            transcript,
            payload_hash,
            previous_hash,
        ]
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass
class HashVerificationResult:
    status: str  # VERIFIED | PARTIAL_CHAIN | UNVERIFIED | MISMATCH
    payload_hash_valid: bool | None
    block_hash_valid: bool | None
    chain_linked: bool | None
    reason: str | None = None


def verify_clinical_note_hashes(
    raw_payload: dict[str, Any],
    *,
    known_previous_block_hash: str | None = None,
) -> HashVerificationResult:
    """Verify SHA-256 v2 payloadHash, auditHash (blockHash), and optional chain continuity."""
    audit_hash = (raw_payload.get("auditHash") or "").strip()
    payload_hash = (raw_payload.get("payloadHash") or "").strip()
    previous_hash = (raw_payload.get("previousHash") or "").strip()

    if not audit_hash or audit_hash == "UNSEALED-OFFLINE":
        return HashVerificationResult(
            status="UNVERIFIED",
            payload_hash_valid=None,
            block_hash_valid=None,
            chain_linked=None,
            reason="Record was not sealed on device",
        )

    # Reconstruct corePayload exactly as localLedger.ts sealLocalRecord() does
    core_payload = dict(raw_payload)
    for transient_key in ("id", "payloadHash", "previousHash", "pdfDocument"):
        core_payload.pop(transient_key, None)
    core_payload["auditHash"] = ""
    if "sealScope" not in core_payload or core_payload["sealScope"] is None:
        core_payload["sealScope"] = "local"

    recomputed_payload_hash = compute_sha256_json(core_payload)
    if payload_hash and recomputed_payload_hash != payload_hash:
        return HashVerificationResult(
            status="MISMATCH",
            payload_hash_valid=False,
            block_hash_valid=None,
            chain_linked=None,
            reason="payloadHash does not match canonical clinical JSON",
        )

    effective_payload_hash = payload_hash or recomputed_payload_hash
    if not previous_hash:
        return HashVerificationResult(
            status="UNVERIFIED",
            payload_hash_valid=True if payload_hash else None,
            block_hash_valid=None,
            chain_linked=None,
            reason="previousHash missing; cannot recompute v2 block hash",
        )

    recomputed_block_hash = compute_block_hash_v2(
        encounter_id=str(raw_payload.get("encounterId") or ""),
        timestamp=str(raw_payload.get("timestamp") or ""),
        unit=str(raw_payload.get("unit") or "Medic 1"),
        clinician=str(raw_payload.get("clinician") or "Field Paramedic"),
        title=str(raw_payload.get("title") or "Clinical handover note"),
        transcript=str(raw_payload.get("transcript") or ""),
        payload_hash=effective_payload_hash,
        previous_hash=previous_hash,
    )

    if recomputed_block_hash != audit_hash:
        return HashVerificationResult(
            status="MISMATCH",
            payload_hash_valid=True if payload_hash else None,
            block_hash_valid=False,
            chain_linked=None,
            reason="auditHash does not match SHA-256 v2 block hash",
        )

    if previous_hash == GENESIS_HASH:
        return HashVerificationResult(
            status="VERIFIED",
            payload_hash_valid=True if payload_hash else None,
            block_hash_valid=True,
            chain_linked=True,
        )

    if known_previous_block_hash is not None:
        if previous_hash == known_previous_block_hash:
            return HashVerificationResult(
                status="VERIFIED",
                payload_hash_valid=True if payload_hash else None,
                block_hash_valid=True,
                chain_linked=True,
            )
        return HashVerificationResult(
            status="PARTIAL_CHAIN",
            payload_hash_valid=True if payload_hash else None,
            block_hash_valid=True,
            chain_linked=False,
            reason="Block hash valid, but previousHash does not match last synced block from this device",
        )

    return HashVerificationResult(
        status="PARTIAL_CHAIN",
        payload_hash_valid=True if payload_hash else None,
        block_hash_valid=True,
        chain_linked=None,
        reason="Block hash valid; predecessor block not yet synced to hospital server",
    )
