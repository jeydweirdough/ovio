"""BIR files (2026-10-22): "Prepare BIR files" is a role's own tick, which no starting role has but the Administrator."""

from modules.finance.auth.permissions import ALL_PERMISSIONS, STARTING_ROLES



def test_no_starting_role_but_the_administrator_prepares_bir_files():
    assert "bir.prepare" in ALL_PERMISSIONS
    holders = [name for _, name, _, perms in STARTING_ROLES if "bir.prepare" in perms]
    assert holders == ["Administrator"]

