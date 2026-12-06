"""The pre-commit hook (2026-12-06): an empty commit (`git commit --allow-empty`) has no staged files, and the emoji
check then scanned the whole folder, gitignored scratch/ and installed packages included, and refused the commit."""
from pipeline_academic import check_no_emoji, check_personal


def test_hook_scans_only_staged_files():
    assert 'if [ -n "$STAGED" ]' in check_personal.HOOK
    assert "check_no_emoji.py $(git diff" not in check_personal.HOOK


def test_full_scan_skips_working_files_and_installed_packages():
    assert {"scratch", ".venv", "node_modules"} <= check_no_emoji.SKIP
