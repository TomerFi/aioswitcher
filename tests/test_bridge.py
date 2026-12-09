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

"""Switcher integration UDP bridge module test cases."""
import socket
from asyncio import sleep
from binascii import unhexlify
from pathlib import Path
from struct import pack
from unittest.mock import Mock, patch

from assertpy import assert_that
from pytest import fixture, mark

from aioswitcher.bridge import (
    SWITCHER_UDP_MULTICAST_GROUP,
    SwitcherBridge,
    UdpClientProtocol,
    _join_multicast_group,
)

pytestmark = mark.asyncio


@fixture
def mock_callback():
    return Mock()


@fixture
def udp_broadcast_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    server.settimeout(0.2)
    return server


@fixture
def unused_udp_broadcast_port(unused_udp_port_factory):
    port = unused_udp_port_factory()
    with patch("aioswitcher.bridge.SWITCHER_UDP_BROADCAST_PORTS", [port]):
        yield port


@patch("logging.Logger.info")
async def test_stopping_before_started_and_establishing_a_connection_should_write_to_the_info_output(mock_info, unused_udp_broadcast_port, mock_callback):
    port = unused_udp_broadcast_port
    bridge = SwitcherBridge(mock_callback)
    assert_that(bridge.is_running).is_false()
    await bridge.stop()
    mock_info.assert_called_with("udp bridge on port %s not started", port)


async def test_bridge_operation_as_a_context_manager(unused_udp_broadcast_port, mock_callback):
    async with SwitcherBridge(mock_callback) as bridge:
        assert_that(bridge.is_running).is_true()


async def test_bridge_start_and_stop_operations(unused_udp_broadcast_port, mock_callback):
    bridge = SwitcherBridge(mock_callback)
    assert_that(bridge.is_running).is_false()
    await bridge.start()
    assert_that(bridge.is_running).is_true()
    await bridge.stop()
    assert_that(bridge.is_running).is_false()


async def test_bridge_callback_loading(udp_broadcast_server, unused_udp_broadcast_port, mock_callback, resource_path):
    port = unused_udp_broadcast_port
    sut_v2_off_datagram = Path(f'{resource_path}_v2_off.txt').read_text().replace('\n', '').encode()
    sut_power_plug_off_datagram = Path(f'{resource_path}_power_plug_off.txt').read_text().replace('\n', '').encode()

    async with SwitcherBridge(mock_callback):
        udp_broadcast_server.sendto(unhexlify(sut_v2_off_datagram), ("localhost", port))
        await sleep(0.2)
        udp_broadcast_server.sendto(unhexlify(sut_power_plug_off_datagram), ("localhost", port))
        await sleep(0.2)

    assert_that(mock_callback.call_count).is_equal_to(2)


@patch("aioswitcher.bridge.logger.debug")
async def test_malformed_datagram_is_skipped_and_logged(mock_debug):
    # A datagram whose parse raises (for example an unknown device model mapping
    # to a KeyError) must be dropped rather than propagated into the event loop,
    # and the debug log must identify the sender and the raw packet so a future
    # malformed packet can be traced.
    data = b"\xfe\xf0malformed"
    addr = ("127.0.0.1", 20002)
    raising_callback = Mock(side_effect=KeyError("ffff"))
    protocol = UdpClientProtocol(raising_callback)
    # Must not raise.
    protocol.datagram_received(data, addr)
    raising_callback.assert_called_once()
    mock_debug.assert_called_once()
    logged_args = mock_debug.call_args.args
    assert_that(logged_args).contains(addr)
    assert_that(logged_args).contains(data.hex())


@patch("aioswitcher.bridge.logger.debug")
async def test_malformed_datagram_log_redacts_the_device_key(mock_debug):
    data = b"\xfe\xf0" + b"\x00" * 38 + b"\xab" + b"\x00" * 10
    protocol = UdpClientProtocol(Mock(side_effect=KeyError("ffff")))
    protocol.datagram_received(data, ("127.0.0.1", 20002))
    raw_hex = data.hex()
    assert_that(mock_debug.call_args.args).contains(raw_hex[:80] + "xx" + raw_hex[82:])
    assert_that(mock_debug.call_args.args).does_not_contain(raw_hex)


async def test_bridge_listener_socket_has_reuseaddr(unused_udp_broadcast_port, mock_callback):
    port = unused_udp_broadcast_port
    async with SwitcherBridge(mock_callback) as bridge:
        sock = bridge._transports[port].get_extra_info("socket")
        reuseaddr = sock.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR)
        assert_that(reuseaddr).is_not_zero()


async def test_join_multicast_group_configures_the_socket():
    sock = Mock()
    _join_multicast_group(sock, "239.145.145.145")
    sock.setsockopt.assert_called_once_with(
        socket.IPPROTO_IP,
        socket.IP_ADD_MEMBERSHIP,
        pack(
            "4s4s",
            socket.inet_aton("239.145.145.145"),
            socket.inet_aton("0.0.0.0"),
        ),
    )


async def test_bridge_joins_the_multicast_group_on_new_version_ports(
    unused_udp_broadcast_port, mock_callback
):
    port = unused_udp_broadcast_port
    with (
        patch("aioswitcher.bridge.SWITCHER_UDP_MULTICAST_PORTS", [port]),
        patch("aioswitcher.bridge._join_multicast_group") as mock_join,
    ):
        async with SwitcherBridge(mock_callback) as sut:
            mock_join.assert_called_once()
            joined_sock, group = mock_join.call_args.args
            assert_that(group).is_equal_to(SWITCHER_UDP_MULTICAST_GROUP)
            listener_sock = sut._transports[port].get_extra_info("socket")
            assert_that(joined_sock.fileno()).is_equal_to(listener_sock.fileno())


async def test_bridge_does_not_join_the_multicast_group_on_legacy_ports(
    unused_udp_broadcast_port, mock_callback
):
    with (
        patch("aioswitcher.bridge.SWITCHER_UDP_MULTICAST_PORTS", []),
        patch("aioswitcher.bridge._join_multicast_group") as mock_join,
    ):
        async with SwitcherBridge(mock_callback) as sut:
            assert_that(sut.is_running).is_true()
            mock_join.assert_not_called()


@patch("aioswitcher.bridge.logger.warning")
async def test_bridge_keeps_running_when_the_multicast_join_fails(
    mock_warning, unused_udp_broadcast_port, mock_callback
):
    port = unused_udp_broadcast_port
    with (
        patch("aioswitcher.bridge.SWITCHER_UDP_MULTICAST_PORTS", [port]),
        patch(
            "aioswitcher.bridge._join_multicast_group",
            side_effect=OSError("no multicast route"),
        ),
    ):
        sut = SwitcherBridge(mock_callback)
        await sut.start()
        assert_that(sut.is_running).is_true()
        transport = sut._transports.get(port)
        assert_that(transport).is_not_none()
        assert_that(transport.is_closing()).is_false()
        mock_warning.assert_called_once()
        await sut.stop()
