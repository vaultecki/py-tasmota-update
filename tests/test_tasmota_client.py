from __future__ import annotations

import requests
import requests_mock as rm_module

from tasmota_update import tasmota_client
from tasmota_update.models import DefaultConfig, DeviceCredentials, DeviceStatus

STATUS_OK = {"Status": {"Module": 18, "FriendlyName": ["Plug 1"]}}


def test_probe_true_for_tasmota_response(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    assert tasmota_client.probe("10.0.0.5") is True


def test_probe_false_for_non_tasmota_response(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json={"unrelated": True})

    assert tasmota_client.probe("10.0.0.5") is False


def test_probe_false_on_connection_error(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", exc=requests.exceptions.ConnectionError)

    assert tasmota_client.probe("10.0.0.5") is False


def test_fetch_device_online_sets_module_name(requests_mock: rm_module.Mocker) -> None:
    requests_mock.get("http://10.0.0.5/cm", json=STATUS_OK)

    device = tasmota_client.fetch_device("10.0.0.5")

    assert device.status == DeviceStatus.ONLINE
    assert device.module_name == "Plug 1"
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
