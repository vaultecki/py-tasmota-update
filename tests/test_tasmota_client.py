from __future__ import annotations

import pytest
import requests
import requests_mock as rm_module

from tasmota_update import tasmota_client
from tasmota_update.models import DefaultConfig, DeviceCredentials, DeviceStatus

STATUS_OK = {
    "Status": {"Module": 18, "FriendlyName": ["Plug 1"]},
    "StatusFWR": {"Version": "13.4.0(release-tasmota)"},
}
AUTH_WARNING = {"WARNING": "Need user=<username>&password=<password>"}


def test_probe_true_for_tasmota_response(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    assert tasmota_client.probe("10.0.0.5") is True


def test_probe_false_for_non_tasmota_response(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"unrelated": True})

    assert tasmota_client.probe("10.0.0.5") is False


def test_probe_true_for_401_auth_warning(requests_mock: rm_module.Mocker) -> None:
    """Tasmota answers HTTP 401 + a WARNING JSON body when auth is missing/wrong.

    This must still count as "found a Tasmota device", not as unreachable.
    """
    requests_mock.get("http://10.0.0.5/cm", status_code=401, json=AUTH_WARNING)

    assert tasmota_client.probe("10.0.0.5") is True


def test_fetch_device_online_for_401_auth_warning(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", status_code=401, json=AUTH_WARNING)

    device = tasmota_client.fetch_device("10.0.0.5")

    assert device.status == DeviceStatus.ONLINE
    assert device.needs_auth is True
    assert device.firmware_version == ""


def test_probe_false_on_connection_error(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", exc=requests.exceptions.ConnectionError)

    assert tasmota_client.probe("10.0.0.5") is False


def test_fetch_device_online_sets_module_name(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    device = tasmota_client.fetch_device("10.0.0.5")

    assert device.status == DeviceStatus.ONLINE
    assert device.module_name == "Plug 1"


def test_fetch_device_sets_firmware_version(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    device = tasmota_client.fetch_device("10.0.0.5")

    assert device.firmware_version == "13.4.0(release-tasmota)"
    assert device.needs_auth is False
    assert device.last_seen is not None


def test_fetch_device_offline_on_timeout(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", exc=requests.exceptions.ConnectTimeout)

    device = tasmota_client.fetch_device("10.0.0.5")

    assert device.status == DeviceStatus.OFFLINE
    assert device.last_seen is None


def test_send_command_uses_credentials(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    tasmota_client.send_command(
        "10.0.0.5", "Status", DeviceCredentials(username="admin", password="secret")
    )

    request = requests_mock.last_request
    assert request is not None
    assert request.qs["user"] == ["admin"]
    assert request.qs["password"] == ["secret"]


def test_trigger_upgrade_success(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"Upgrade": "1"})

    result = tasmota_client.trigger_upgrade("10.0.0.5")

    assert result.success is True


def test_trigger_upgrade_failure(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", exc=requests.exceptions.ConnectionError)

    result = tasmota_client.trigger_upgrade("10.0.0.5")

    assert result.success is False


def test_trigger_upgrade_fails_on_auth_warning(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", status_code=401, json=AUTH_WARNING)

    result = tasmota_client.trigger_upgrade("10.0.0.5")

    assert result.success is False
    assert "user" in result.message.lower()


def test_build_backlog_command_omits_empty_fields() -> None:
    config = DefaultConfig(mqtt_host="mqtt.local", mqtt_port="1883")

    backlog = tasmota_client.build_backlog_command(config)

    assert backlog == "MqttHost mqtt.local;MqttPort 1883"


def test_build_backlog_command_includes_extra() -> None:
    config = DefaultConfig(mqtt_host="mqtt.local", extra_backlog="Timer1 {...}")

    backlog = tasmota_client.build_backlog_command(config)

    assert backlog == "MqttHost mqtt.local;Timer1 {...}"


def test_build_backlog_command_empty_config() -> None:
    assert tasmota_client.build_backlog_command(DefaultConfig()) == ""


def test_apply_default_config_empty_is_noop(requests_mock: rm_module.Mocker) -> None:
    result = tasmota_client.apply_default_config("10.0.0.5", DefaultConfig())

    assert result.success is False
    assert requests_mock.call_count == 0


def test_apply_default_config_sends_backlog(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"Backlog": "Done"})

    result = tasmota_client.apply_default_config(
        "10.0.0.5", DefaultConfig(mqtt_host="mqtt.local")
    )

    assert result.success is True
    request = requests_mock.last_request
    assert request is not None
    assert request.qs["cmnd"] == ["backlog mqtthost mqtt.local"]


def test_apply_default_config_fails_on_auth_warning(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", status_code=401, json=AUTH_WARNING)

    result = tasmota_client.apply_default_config(
        "10.0.0.5", DefaultConfig(mqtt_host="mqtt.local")
    )

    assert result.success is False


@pytest.mark.parametrize("body", [5, None, [], ["Status"], {"Status": "ok"}])
def test_fetch_device_offline_for_foreign_json(
    requests_mock: rm_module.Mocker, body: object
) -> None:
    """Other HTTP servers on the LAN must not abort the whole scan."""
    requests_mock.get("http://10.0.0.5/cm", json=body)

    assert tasmota_client.fetch_device("10.0.0.5").status == DeviceStatus.OFFLINE


def test_fetch_device_accepts_friendly_name_as_string(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"Status": {"FriendlyName": "Plug 1"}})

    assert tasmota_client.fetch_device("10.0.0.5").module_name == "Plug 1"


def test_error_message_does_not_leak_password(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get(
        "http://10.0.0.5/cm",
        exc=requests.exceptions.ConnectionError("url: /cm?user=admin&password=secret"),
    )

    result = tasmota_client.trigger_upgrade("10.0.0.5", DeviceCredentials("admin", "secret"))

    assert result.success is False
    assert "secret" not in result.message


def test_password_without_username_uses_admin(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    tasmota_client.send_command("10.0.0.5", "Status", DeviceCredentials(password="secret"))

    request = requests_mock.last_request
    assert request is not None
    assert request.qs["user"] == ["admin"]
    assert request.qs["password"] == ["secret"]


@pytest.mark.parametrize("answer", ["Unknown", "Error"])
def test_trigger_upgrade_fails_on_rejected_command(
    requests_mock: rm_module.Mocker, answer: str
) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"Command": answer})

    assert tasmota_client.trigger_upgrade("10.0.0.5").success is False


def test_apply_default_config_rejects_separator_in_field(requests_mock: rm_module.Mocker) -> None:
    config = DefaultConfig(mqtt_password="abc;Reset 1")

    result = tasmota_client.apply_default_config("10.0.0.5", config)

    assert result.success is False
    assert "abc" not in result.message
    assert requests_mock.call_count == 0
