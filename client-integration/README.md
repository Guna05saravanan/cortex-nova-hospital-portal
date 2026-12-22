# Cortex Nova Android Client Integration Guide

This folder contains the minimal, offline-first-safe integration update for `field-to-record-android-main/src/serverQueue.ts` in the existing Cortex Nova repository (`https://github.com/akul-sairam/Cortex-Nova`).

## What Changes (and What Is Preserved)

1. **Preserved:**
   - On-device ASR, `offlineExtraction.ts`, `med_lexicon.json`, and allergy safety checks.
   - `localLedger.ts` SHA-256 `v2` hash-chain calculation and `notes-index-v3` / `local-ledger-blocks-v1` encrypted storage.
   - Store-and-forward queue behavior (`pending` persists across restarts and only moves to `sent` after server confirmation).

2. **Added / Fixed for Hospital Server Compatibility:**
   - **Device Token Storage (`loadServerDeviceToken` / `saveServerDeviceToken`):** Stores the hospital-issued `X-Device-Token` in encrypted `secureStorage.ts` (never hardcoded) and attaches it to `POST /api/v1/records/ingest`.
   - **Preserves Versioned `encounterId` (`#v2`, `#v3`):** Sends `item.payload.encounterId || item.id` instead of overwriting `#v2` with `rootId`, so the server's `v2` `blockHash` verification matches the exact `encounterId` sealed on-device.
   - **Idempotency-Key per Version:** Uses `${item.id}:${item.payload.auditHash || 'unsealed'}` or `item.payload.encounterId || item.id` as `Idempotency-Key` so retries reuse the same key while new `#vN` amendments get their own idempotent key.
   - **Confirmation Check (`isSaveConfirmed`):** Recognizes both `{ saved: true }` / `{ status: "success" }` and `record.encounter_id` / `record.encounterId`.
