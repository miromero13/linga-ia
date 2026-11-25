from app.modules.users.service import DEFAULT_PERMISSIONS, DEFAULT_ROLES


def test_physician_role_can_use_translation() -> None:
    assert "translations:use" in DEFAULT_PERMISSIONS
    assert "translations:use" in DEFAULT_ROLES["Physician"]
    assert "translations:use" in DEFAULT_ROLES["Administrator"]
    assert "consultations:write" in DEFAULT_ROLES["Physician"]
    assert "vitals:write" not in DEFAULT_ROLES["Administrator"]
    assert "consultations:write" not in DEFAULT_ROLES["Administrator"]
    assert "vitals:read" in DEFAULT_ROLES["Administrator"]
    assert "consultations:read" in DEFAULT_ROLES["Administrator"]
    assert "appointments:write" in DEFAULT_ROLES["Administrative staff"]
    assert "reports:read" in DEFAULT_ROLES["Administrator"]
