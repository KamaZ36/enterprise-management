from myasnaya_derevnya.modules.pos.presentation.api.v1.agent_schemas import (
    HeartbeatSchema,
)


def test_heartbeat_accepts_unknown_doka_org_id_before_first_scan() -> None:
    payload = {
        "install_id": "install-1",
        "version": "1.0.0",
        "hostname": "PC-01",
        "source": {"doka_org_id": ""},
        "status": "ok",
        "pending_receipts": 0,
        "last_success_at": None,
        "last_error": None,
        "clock_utc": "2026-12-21T12:00:00Z",
    }

    parsed = HeartbeatSchema.model_validate(payload)

    assert parsed.source.doka_org_id == ""
