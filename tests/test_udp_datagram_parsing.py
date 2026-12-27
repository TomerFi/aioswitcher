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

"""Switcher integration broadcast message parsing utility functions test cases."""

from binascii import unhexlify
from pathlib import Path

from assertpy import assert_that
from pytest import mark

from aioswitcher.bridge import DatagramParser
from aioswitcher.device import DeviceState, DeviceType


@mark.parametrize(
    "type_suffix, expected_type",
    [
        ("mini", DeviceType.MINI),
        ("power_plug", DeviceType.POWER_PLUG),
        ("touch", DeviceType.TOUCH),
        ("v2_esp", DeviceType.V2_ESP),
        ("v2_qca", DeviceType.V2_QCA),
        ("v4", DeviceType.V4),
    ],
)
def test_datagram_state_off(resource_path, type_suffix, expected_type):
    sut_datagram = (
        Path(f"{resource_path}_{type_suffix}.txt")
        .read_text()
        .replace("\n", "")
        .encode()
    )

    sut_parser = DatagramParser(unhexlify(sut_datagram))

    assert_that(sut_parser.is_switcher_originator()).is_true()
    assert_that(sut_parser.get_mac_type1()).is_equal_to("12:A1:A2:1A:BC:1A")
    assert_that(sut_parser.get_name()).is_equal_to("My Switcher Boiler")
    assert_that(sut_parser.get_device_id()).is_equal_to("aaaaaa")
    assert_that(sut_parser.get_device_state()).is_equal_to(DeviceState.OFF)
    assert_that(sut_parser.get_device_type()).is_equal_to(expected_type)
    assert_that(sut_parser.get_power_consumption()).is_equal_to(0)
    if not expected_type == DeviceType.POWER_PLUG:
        assert_that(sut_parser.get_remaining()).is_equal_to("00:00:00")
        assert_that(sut_parser.get_auto_shutdown()).is_equal_to("03:00:00")


@mark.parametrize(
    "suffix, expected_auto_shutdown",
    [("", "03:00:00"), ("_byte_134_is_0x05", "00:10:00")],
    ids=["original", "byte_134_is_0x05"],
)
def test_datagram_state_off_heater(
    resource_path: Path, suffix: str, expected_auto_shutdown: str
) -> None:
    """Check the off state for each Heater fixture."""
    sut_datagram = Path(f"{resource_path}{suffix}.txt").read_text().strip()

    sut_parser = DatagramParser(unhexlify(sut_datagram))

    assert_that(sut_parser.is_switcher_originator()).is_true()
    assert_that(sut_parser.get_mac_type2()).is_equal_to("12:A1:A2:1A:BC:1A")
    assert_that(sut_parser.get_name()).is_equal_to("Switcher Heater_96EC")
    assert_that(sut_parser.get_device_id()).is_equal_to("aaaaaa")
    assert_that(sut_parser.get_heater_state()).is_equal_to(DeviceState.OFF)
    assert_that(sut_parser.get_device_type()).is_equal_to(DeviceType.HEATER)
    assert_that(sut_parser.get_heater_power_consumption()).is_equal_to(0)
    assert_that(sut_parser.get_heater_remaining()).is_equal_to("00:00:00")
    assert_that(sut_parser.get_auto_shutdown()).is_equal_to(expected_auto_shutdown)


@mark.parametrize(
    "type_suffix, expected_type",
    [
        ("mini", DeviceType.MINI),
        ("power_plug", DeviceType.POWER_PLUG),
        ("touch", DeviceType.TOUCH),
        ("v2_esp", DeviceType.V2_ESP),
        ("v2_qca", DeviceType.V2_QCA),
        ("v4", DeviceType.V4),
    ],
)
def test_datagram_state_on(resource_path, type_suffix, expected_type):
    sut_datagram = (
        Path(f"{resource_path}_{type_suffix}.txt")
        .read_text()
        .replace("\n", "")
        .encode()
    )

    sut_parser = DatagramParser(unhexlify(sut_datagram))

    assert_that(sut_parser.is_switcher_originator()).is_true()
    assert_that(sut_parser.get_mac_type1()).is_equal_to("12:A1:A2:1A:BC:1A")
    assert_that(sut_parser.get_name()).is_equal_to("My Switcher Boiler")
    assert_that(sut_parser.get_device_id()).is_equal_to("aaaaaa")
    assert_that(sut_parser.get_device_state()).is_equal_to(DeviceState.ON)
    assert_that(sut_parser.get_device_type()).is_equal_to(expected_type)
    assert_that(sut_parser.get_power_consumption()).is_equal_to(2600)
    if not expected_type == DeviceType.POWER_PLUG:
        assert_that(sut_parser.get_remaining()).is_equal_to("01:30:00")
        assert_that(sut_parser.get_auto_shutdown()).is_equal_to("03:00:00")


@mark.parametrize(
    "suffix, expected_power, expected_remaining, expected_auto_shutdown",
    [
        ("", 2600, "01:30:00", "03:00:00"),
        ("_byte_134_is_0x05", 507, "00:09:54", "00:10:00"),
    ],
    ids=["original", "byte_134_is_0x05"],
)
def test_datagram_state_on_heater(
    resource_path: Path,
    suffix: str,
    expected_power: int,
    expected_remaining: str,
    expected_auto_shutdown: str,
) -> None:
    """Check the reported power and timers for each Heater fixture."""
    sut_datagram = Path(f"{resource_path}{suffix}.txt").read_text().strip()

    sut_parser = DatagramParser(unhexlify(sut_datagram))

    assert_that(sut_parser.is_switcher_originator()).is_true()
    assert_that(sut_parser.get_mac_type2()).is_equal_to("12:A1:A2:1A:BC:1A")
    assert_that(sut_parser.get_name()).is_equal_to("Switcher Heater_96EC")
    assert_that(sut_parser.get_device_id()).is_equal_to("aaaaaa")
    assert_that(sut_parser.get_heater_state()).is_equal_to(DeviceState.ON)
    assert_that(sut_parser.get_device_type()).is_equal_to(DeviceType.HEATER)
    assert_that(sut_parser.get_heater_power_consumption()).is_equal_to(expected_power)
    assert_that(sut_parser.get_heater_remaining()).is_equal_to(expected_remaining)
    assert_that(sut_parser.get_auto_shutdown()).is_equal_to(expected_auto_shutdown)


def test_heater_power_defaults_to_original_offset(resource_path: Path) -> None:
    """Check the original power offset for a different value at byte 134."""
    original_fixture = resource_path.with_name("test_datagram_state_on_heater.txt")
    sut_datagram = bytearray.fromhex(original_fixture.read_text())
    sut_datagram[134] = 0x01

    sut_parser = DatagramParser(bytes(sut_datagram))

    assert_that(sut_parser.get_heater_power_consumption()).is_equal_to(2600)


@mark.parametrize("type_suffix", ["too_short", "wrong_start"])
def test_a_faulty_datagram(resource_path, type_suffix):
    sut_datagram = (
        Path(f"{resource_path}_{type_suffix}.txt")
        .read_text()
        .replace("\n", "")
        .encode()
    )
    sut_parser = DatagramParser(unhexlify(sut_datagram))
    assert_that(sut_parser.is_switcher_originator()).is_false()
