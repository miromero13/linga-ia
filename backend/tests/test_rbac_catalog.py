from app.modules.users.service import DEFAULT_PERMISSIONS, DEFAULT_ROLES


def test_physician_role_can_use_translation() -> None:
    assert "translations:use" in DEFAULT_PERMISSIONS
    assert "translations:use" in DEFAULT_ROLES["Physician"]
    assert "translations:use" in DEFAULT_ROLES["Administrator"]
