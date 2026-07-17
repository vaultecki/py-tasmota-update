from __future__ import annotations

import requests
import requests_mock as rm_module

from tasmota_update import firmware_check


def test_fetch_latest_version_parses_tag_name(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get(firmware_check.LATEST_RELEASE_URL, json={"tag_name": "v14.4.0"})

    assert firmware_check.fetch_latest_version() == "14.4.0"


def test_fetch_latest_version_handles_tag_without_v_prefix(
    requests_mock: rm_module.Mocker,
) -> None:
    requests_mock.get(firmware_check.LATEST_RELEASE_URL, json={"tag_name": "13.2.0"})

    assert firmware_check.fetch_latest_version() == "13.2.0"


def test_fetch_latest_version_none_on_connection_error(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get(firmware_check.LATEST_RELEASE_URL, exc=requests.exceptions.ConnectionError)

    assert firmware_check.fetch_latest_version() is None


def test_fetch_latest_version_none_on_malformed_payload(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get(firmware_check.LATEST_RELEASE_URL, json={"unexpected": True})

    assert firmware_check.fetch_latest_version() is None


def test_fetch_latest_version_none_on_non_json(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get(firmware_check.LATEST_RELEASE_URL, text="not json")

    assert firmware_check.fetch_latest_version() is None


def test_parse_version_strips_trailing_text() -> None:
    assert firmware_check.parse_version("13.4.0(release-tasmota)") == (13, 4, 0)


def test_parse_version_empty_for_unparseable_text() -> None:
    assert firmware_check.parse_version("") == ()
    assert firmware_check.parse_version("unknown") == ()


def test_is_update_available_true_for_newer_minor() -> None:
    assert firmware_check.is_update_available("13.4.0", "14.4.0") is True


def test_is_update_available_false_for_same_version() -> None:
    assert firmware_check.is_update_available("13.4.0(release-tasmota)", "13.4.0") is False


def test_is_update_available_false_for_older_latest() -> None:
    assert firmware_check.is_update_available("14.4.0", "13.4.0") is False


def test_is_update_available_handles_different_length_versions() -> None:
    assert firmware_check.is_update_available("13.4", "13.4.1") is True
    assert firmware_check.is_update_available("13.4.0", "13.4") is False


def test_is_update_available_false_when_unparseable() -> None:
    assert firmware_check.is_update_available("", "14.4.0") is False
    assert firmware_check.is_update_available("13.4.0", "") is False
