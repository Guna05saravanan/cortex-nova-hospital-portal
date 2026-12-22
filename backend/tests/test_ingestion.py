from app.services.hash_verifier import GENESIS_HASH, compute_block_hash_v2, compute_sha256_json

DEV_DEVICE_TOKEN = "cn-dev-medic1-token-change-in-prod"


def _build_sealed_note(encounter_id: str, previous_hash: str = GENESIS_HASH, transcript: str = "Patient given 4mg ondansetron IV.") -> dict:
    core = {
        "resourceType": "Bundle",
        "encounterId": encounter_id,
        "timestamp": "2026-12-22T10:15:00Z",
        "unit": "Medic 1",
        "clinician": "Field Paramedic",
        "title": "Ondansetron 4 mg IV",
        "transcript": transcript,
        "reviewStatus": "PENDING",
        "sealScope": "local",
        "auditHash": "",
        "patient": {
            "name": "John Doe",
            "patient_id": "PT-1001",
            "age": 45,
            "age_unit": "years",
            "sex": "male",
            "allergy_status": "REPORTED",
        },
        "incident": {
            "incident_id": "INC-900",
            "location": "Main St & 5th",
            "transport_priority": "EMERGENT",
        },
        "chiefComplaint": "Chest pain and nausea",
        "entry": [
            {
                "resource": "MedicationAdministration",
                "drug": "ondansetron",
                "dosage": {"value": 4, "unit": "mg", "route": "IV"},
                "status": "COMPLETED",
                "effectiveTime": "10:14",
            }
        ],
        "vitals": [
            {"label": "BP", "value": "148/92", "unit": "mmHg", "abnormal": True, "severity": "HIGH"}
        ],
        "allergiesStructured": [
            {"allergen": "Penicillin", "reaction": "Rash", "severity": "MODERATE"}
        ],
        "alerts": ["Hypertensive BP reading"],
    }
    payload_hash = compute_sha256_json(core)
    block_hash = compute_block_hash_v2(
        encounter_id=encounter_id,
        timestamp=core["timestamp"],
        unit=core["unit"],
        clinician=core["clinician"],
        title=core["title"],
        transcript=core["transcript"],
        payload_hash=payload_hash,
        previous_hash=previous_hash,
    )
    return {
        **core,
        "auditHash": block_hash,
        "payloadHash": payload_hash,
        "previousHash": previous_hash,
    }


def test_ingest_verified_record_and_idempotency(client):
    note = _build_sealed_note("LOC-1766379000-AA11")
    headers = {
        "X-Device-Token": DEV_DEVICE_TOKEN,
        "Idempotency-Key": "LOC-1766379000-AA11",
    }

    resp1 = client.post("/api/v1/records/ingest", json=note, headers=headers)
    assert resp1.status_code == 201
    body1 = resp1.json()
    assert body1["status"] == "success"
    assert body1["saved"] is True
    assert body1["encounter_id"] == "LOC-1766379000-AA11"
    assert body1["verification_status"] == "VERIFIED"

    # Retry with same Idempotency-Key returns 200 without duplicating
    resp2 = client.post("/api/v1/records/ingest", json=note, headers=headers)
    assert resp2.status_code == 200
    assert resp2.json()["record_id"] == body1["record_id"]

    # Second chained record referencing first block's hash
    note2 = _build_sealed_note("LOC-1766379060-BB22", previous_hash=note["auditHash"])
    resp3 = client.post(
        "/api/v1/records/ingest",
        json=note2,
        headers={"X-Device-Token": DEV_DEVICE_TOKEN, "Idempotency-Key": "LOC-1766379060-BB22"},
    )
    assert resp3.status_code == 201
    assert resp3.json()["verification_status"] == "VERIFIED"


def test_ingest_idempotency_conflict_and_tamper_detection(client):
    note = _build_sealed_note("LOC-1766379100-CC33")
    headers = {"X-Device-Token": DEV_DEVICE_TOKEN, "Idempotency-Key": "KEY-1"}
    assert client.post("/api/v1/records/ingest", json=note, headers=headers).status_code == 201

    # Different payload with same Idempotency-Key -> 409
    note_diff = _build_sealed_note("LOC-1766379100-CC33", transcript="Modified transcript")
    assert client.post("/api/v1/records/ingest", json=note_diff, headers=headers).status_code == 409

    # Tampered payload without updating payloadHash -> MISMATCH
    tampered = _build_sealed_note("LOC-1766379200-DD44")
    tampered["transcript"] = "Tampered after sealing"
    tamper_resp = client.post(
        "/api/v1/records/ingest",
        json=tampered,
        headers={"X-Device-Token": DEV_DEVICE_TOKEN, "Idempotency-Key": "KEY-TAMPER"},
    )
    assert tamper_resp.status_code == 201
    assert tamper_resp.json()["verification_status"] == "MISMATCH"


def test_ingest_auth_and_validation(client):
    note = _build_sealed_note("LOC-1766379300-EE55")
    assert client.post("/api/v1/records/ingest", json=note).status_code == 401
    assert client.post("/api/v1/records/ingest", json=note, headers={"X-Device-Token": "wrong"}).status_code == 401
    assert client.post(
        "/api/v1/records/ingest",
        json={"resourceType": "Bundle"},  # missing encounterId & auditHash
        headers={"X-Device-Token": DEV_DEVICE_TOKEN},
    ).status_code == 422


def test_staff_list_and_detail_records(client):
    note = _build_sealed_note("LOC-1766379400-FF66")
    ingest_resp = client.post(
        "/api/v1/records/ingest",
        json=note,
        headers={"X-Device-Token": DEV_DEVICE_TOKEN, "Idempotency-Key": "KEY-LIST"},
    )
    record_id = ingest_resp.json()["record_id"]

    doc_token = client.post(
        "/api/v1/auth/login",
        json={"email": "doctor@cortexnova.local", "password": "DoctorPassword123!"},
    ).json()["access_token"]

    list_resp = client.get(
        "/api/v1/records?search=LOC-1766379400",
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["total"] == 1
    assert data["stats"]["total_records"] == 1
    assert data["items"][0]["encounter_id"] == "LOC-1766379400-FF66"

    detail_resp = client.get(
        f"/api/v1/records/{record_id}",
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert detail_resp.status_code == 200
    assert detail_resp.json()["clinical_data"]["chiefComplaint"] == "Chest pain and nausea"
