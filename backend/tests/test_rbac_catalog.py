from app.modules.users.service import DEFAULT_ROLES


def test_clinical_role_permissions_preserve_separation() -> None:
    assert "consultations:write" in DEFAULT_ROLES["Physician"]
    assert "vitals:write" not in DEFAULT_ROLES["Administrator"]
    assert "consultations:write" not in DEFAULT_ROLES["Administrator"]
    assert "vitals:read" in DEFAULT_ROLES["Administrator"]
    assert "consultations:read" in DEFAULT_ROLES["Administrator"]
    assert "appointments:write" in DEFAULT_ROLES["Administrative staff"]
    assert "reports:read" in DEFAULT_ROLES["Administrator"]
