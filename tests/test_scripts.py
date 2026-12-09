# Copyright Tomer Figenblat.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Switcher integration CLI scripts entry points test cases."""

from importlib.metadata import entry_points
from unittest.mock import patch

from assertpy import assert_that
from pytest import mark, raises

from aioswitcher.bridge import (
    SWITCHER_UDP_MULTICAST_GROUP,
    SWITCHER_UDP_MULTICAST_PORTS,
    SWITCHER_UDP_PORT_TYPE1,
    SWITCHER_UDP_PORT_TYPE1_NEW_VERSION,
)
from aioswitcher.scripts.get_device_login_key import listen_udp

EXPECTED_CONSOLE_SCRIPTS = {
    "switcher-control-device": "aioswitcher.scripts.control_device:main",
    "switcher-discover-devices": "aioswitcher.scripts.discover_devices:main",
    "switcher-get-device-login-key": "aioswitcher.scripts.get_device_login_key:main",
    "switcher-validate-token": "aioswitcher.scripts.validate_token:main",
}


def _aioswitcher_console_scripts():
    return {
        ep.name: ep
        for ep in entry_points(group="console_scripts")
        if ep.dist is not None and ep.dist.name == "aioswitcher"
    }


def test_console_scripts_are_registered_with_the_expected_targets():
    sut = {name: ep.value for name, ep in _aioswitcher_console_scripts().items()}
    assert_that(sut).is_equal_to(EXPECTED_CONSOLE_SCRIPTS)


@mark.parametrize("command", EXPECTED_CONSOLE_SCRIPTS)
def test_console_script_help_should_print_usage_with_the_command_name(command, capsys):
    sut = _aioswitcher_console_scripts()[command].load()
    with patch("sys.argv", [command, "--help"]), raises(SystemExit) as sut_exit:
        sut()
    assert_that(sut_exit.value.code).is_equal_to(0)
    assert_that(capsys.readouterr().out).starts_with(f"usage: {command} ")


@mark.parametrize("port", SWITCHER_UDP_MULTICAST_PORTS)
def test_listen_udp_joins_the_multicast_group_on_new_version_ports(port):
    with (
        patch("aioswitcher.scripts.get_device_login_key.socket.socket") as mock_socket,
        patch(
            "aioswitcher.scripts.get_device_login_key._join_multicast_group"
        ) as mock_join,
        patch(
            "aioswitcher.scripts.get_device_login_key.time.time",
            side_effect=[0.0, 3.0],
        ),
    ):
        sut = mock_socket.return_value
        listen_udp("111.222.11.22", port)

    sut.bind.assert_called_once_with(("", port))
    mock_join.assert_called_once_with(sut, SWITCHER_UDP_MULTICAST_GROUP)
    sut.close.assert_called_once()


def test_listen_udp_prints_a_warning_and_keeps_listening_when_the_join_fails(
    capsys,
):
    datagram = b"\x00" * 40 + bytes.fromhex("ab")
    with (
        patch("aioswitcher.scripts.get_device_login_key.socket.socket") as mock_socket,
        patch(
            "aioswitcher.scripts.get_device_login_key._join_multicast_group",
            side_effect=OSError("no multicast route"),
        ) as mock_join,
        patch(
            "aioswitcher.scripts.get_device_login_key.time.time",
            side_effect=[0.0, 0.0, 0.0],
        ),
    ):
        sut = mock_socket.return_value
        sut.recvfrom.return_value = (datagram, ("111.222.11.22", 10002))
        listen_udp("111.222.11.22", SWITCHER_UDP_PORT_TYPE1_NEW_VERSION)

    mock_join.assert_called_once_with(sut, SWITCHER_UDP_MULTICAST_GROUP)
    output = capsys.readouterr().out
    assert_that(output).contains("failed to join multicast group")
    assert_that(output).contains("Received device key: ab")
    sut.recvfrom.assert_called_once()
    sut.close.assert_called_once()


def test_listen_udp_does_not_join_the_multicast_group_on_legacy_ports():
    with (
        patch("aioswitcher.scripts.get_device_login_key.socket.socket") as mock_socket,
        patch(
            "aioswitcher.scripts.get_device_login_key._join_multicast_group"
        ) as mock_join,
        patch(
            "aioswitcher.scripts.get_device_login_key.time.time",
            side_effect=[0.0, 3.0],
        ),
    ):
        sut = mock_socket.return_value
        listen_udp("111.222.11.22", SWITCHER_UDP_PORT_TYPE1)

    sut.bind.assert_called_once_with(("", SWITCHER_UDP_PORT_TYPE1))
    mock_join.assert_not_called()
    sut.close.assert_called_once()
