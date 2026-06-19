from pathlib import Path

from yt_project.account_manager import describe_long_upload_risk, should_block_long_upload


def test_describe_long_upload_risk_allows_long_video_for_allowed_status():
    blocked, message = describe_long_upload_risk(duration_seconds=16 * 60, long_uploads_status="allowed")

    assert blocked is False
    assert "Aman" in message


def test_describe_long_upload_risk_blocks_long_video_for_eligible_status():
    blocked, message = describe_long_upload_risk(duration_seconds=16 * 60, long_uploads_status="eligible")

    assert blocked is True
    assert ">15 menit" in message
    assert "eligible" in message


def test_should_block_long_upload_ignores_short_video():
    assert should_block_long_upload(duration_seconds=12 * 60, long_uploads_status="disallowed") is False
