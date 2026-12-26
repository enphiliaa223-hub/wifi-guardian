"""Tes fondasi keselamatan: mode, izin, validasi subnet, dan konfigurasi."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Network

import pytest

from app.core.config import AppConfig, ConfigError
from app.core.modes import Mode, SafetyGuard, describe_modes, parse_mode
from app.core.validators import (
    SafetyError,
    is_private_home_network,
    parse_ipv4_cidr,
    validate_authorized_subnet,
    validate_target_ip,
)


# ---------------------------------------------------------------------------
# Mode dan metadata
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("A", Mode.EDUCATION),
        ("b", Mode.HOME_DEFENSE),
        (" Mode C ", Mode.ISOLATED_SIMULATION),
        ("MODE B", Mode.HOME_DEFENSE),
        (Mode.EDUCATION, Mode.EDUCATION),
    ],
)
def test_parse_mode_accepts_valid_codes(text, expected):
    assert parse_mode(text) is expected


@pytest.mark.parametrize("text", ["", "D", "MODE X", None, "AB"])
def test_parse_mode_rejects_unknown_codes(text):
    with pytest.raises(SafetyError):
        parse_mode(text)


def test_describe_modes_returns_three_safe_modes():
    modes = describe_modes()
    assert [item["code"] for item in modes] == ["A", "B", "C"]

    by_code = {item["code"]: item for item in modes}
    assert by_code["A"]["requires_confirmation"] is False
    assert by_code["B"]["requires_confirmation"] is True
    assert by_code["C"]["requires_confirmation"] is True
    assert by_code["B"]["confirmation_phrase"] == "SAYA MENGERTI"
    assert by_code["C"]["confirmation_phrase"] == "SIMULASI TERISOLASI"


# ---------------------------------------------------------------------------
# Kebijakan izin
# ---------------------------------------------------------------------------


def test_education_mode_has_no_network_or_simulation_access():
    mode = Mode.EDUCATION
    assert SafetyGuard.can_access_learning(mode).allowed is True
    assert SafetyGuard.can_inspect_network(mode).allowed is False
    assert SafetyGuard.can_run_monitoring(mode).allowed is False
    assert SafetyGuard.can_open_isolated_lab(mode).allowed is False


def test_home_defense_allows_inspection_but_not_attack_labs():
    mode = Mode.HOME_DEFENSE
    assert SafetyGuard.can_inspect_network(mode).allowed is True
    assert SafetyGuard.can_run_monitoring(mode).allowed is True
    assert SafetyGuard.can_open_isolated_lab(mode).allowed is False


def test_isolated_mode_allows_only_isolated_labs():
    mode = Mode.ISOLATED_SIMULATION
    assert SafetyGuard.can_open_isolated_lab(mode).allowed is True
    assert SafetyGuard.can_inspect_network(mode).allowed is False
    assert SafetyGuard.can_run_monitoring(mode).allowed is False


def test_privileged_operations_and_router_admin_are_always_denied():
    for mode in Mode:
        for confirmed in (False, True):
            decision = SafetyGuard.can_perform_privileged_operation(
                mode, user_confirmed=confirmed
            )
            assert decision.allowed is False
            assert "tidak menjalankan" in decision.reason

        router = SafetyGuard.can_access_router_admin(mode)
        assert router.allowed is False
        assert "router" in router.reason


def test_valid_active_discovery_is_allowed_on_authorized_local_subnet():
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        "192.168.1.0/24",
        user_confirmed=True,
        interface_subnet="192.168.1.0/24",
    )
    assert decision.allowed is True
    assert "192.168.1.0/24" in decision.reason


@pytest.mark.parametrize("mode", [Mode.EDUCATION, Mode.ISOLATED_SIMULATION])
def test_active_discovery_denied_outside_mode_b(mode):
    decision = SafetyGuard.can_run_active_discovery(
        mode,
        "192.168.1.0/24",
        user_confirmed=True,
        interface_subnet="192.168.1.0/24",
    )
    assert decision.allowed is False


def test_active_discovery_requires_explicit_confirmation():
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        "192.168.1.0/24",
        user_confirmed=False,
        interface_subnet="192.168.1.0/24",
    )
    assert decision.allowed is False
    assert "konfirmasi" in decision.reason.lower()


@pytest.mark.parametrize("subnet", [None, "", "   "])
def test_active_discovery_requires_authorized_subnet(subnet):
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        subnet,
        user_confirmed=True,
    )
    assert decision.allowed is False


def test_active_discovery_denies_subnet_outside_local_interface():
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        "192.168.2.0/24",
        user_confirmed=True,
        interface_subnet="192.168.1.0/24",
    )
    assert decision.allowed is False
    assert "antarmuka lokal" in decision.reason


@pytest.mark.parametrize(
    "subnet",
    [
        "8.8.8.0/24",          # publik
        "172.32.0.0/24",       # di luar 172.16.0.0/12
        "100.64.0.0/24",       # CGNAT, bukan RFC 1918
        "127.0.0.0/24",        # loopback
        "169.254.1.0/24",      # link-local
        "fd00:1234::/64",      # IPv6
        "192.168.1.10/24",     # bit host
        "bukan-cidr",
    ],
)
def test_active_discovery_denies_invalid_or_non_home_subnets(subnet):
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        subnet,
        user_confirmed=True,
    )
    assert decision.allowed is False


def test_active_discovery_denies_subnet_larger_than_limit():
    decision = SafetyGuard.can_run_active_discovery(
        Mode.HOME_DEFENSE,
        "10.0.0.0/23",  # 512 alamat, melebihi 256
        user_confirmed=True,
        interface_subnet="10.0.0.0/16",
    )
    assert decision.allowed is False
    assert "terlalu luas" in decision.reason


# ---------------------------------------------------------------------------
# Validator subnet dan target
# ---------------------------------------------------------------------------


def test_parse_ipv4_cidr_normalizes_valid_network():
    network = parse_ipv4_cidr(" 192.168.10.0/24 ")
    assert network == IPv4Network("192.168.10.0/24")
    assert parse_ipv4_cidr(network) is network


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, "192.168.1.5/24", "192.168.1.0/33", "fd00::/64", "abc"],
)
def test_parse_ipv4_cidr_rejects_invalid_input(value):
    with pytest.raises(SafetyError):
        parse_ipv4_cidr(value)


@pytest.mark.parametrize(
    ("cidr", "expected"),
    [
        ("10.0.2.0/24", True),
        ("172.16.5.0/24", True),
        ("172.31.255.0/24", True),
        ("192.168.0.0/24", True),
        ("172.32.0.0/24", False),
        ("8.8.8.0/24", False),
        ("100.64.0.0/24", False),
        ("127.0.0.0/24", False),
    ],
)
def test_is_private_home_network(cidr, expected):
    assert is_private_home_network(IPv4Network(cidr)) is expected


def test_validate_authorized_subnet_accepts_local_private_subnet():
    network = validate_authorized_subnet(
        "10.0.2.0/24", interface_subnet="10.0.2.0/24"
    )
    assert network == IPv4Network("10.0.2.0/24")


def test_validate_authorized_subnet_respects_custom_size_limit():
    with pytest.raises(SafetyError, match="terlalu luas"):
        validate_authorized_subnet("10.0.2.0/24", max_hosts=128)


def test_validate_target_ip_accepts_host_inside_authorized_subnet():
    assert validate_target_ip("192.168.1.25", "192.168.1.0/24") == IPv4Address(
        "192.168.1.25"
    )


@pytest.mark.parametrize(
    "target",
    [
        "192.168.2.25",   # di luar subnet
        "192.168.1.0",    # alamat jaringan
        "192.168.1.255",  # broadcast
        "fd00::1",        # IPv6
        "bukan-ip",
        "",
    ],
)
def test_validate_target_ip_rejects_invalid_targets(target):
    with pytest.raises(SafetyError):
        validate_target_ip(target, "192.168.1.0/24")


# ---------------------------------------------------------------------------
# Konfigurasi aman
# ---------------------------------------------------------------------------


def test_default_config_binds_only_loopback_on_port_5000():
    config = AppConfig()
    assert config.host == "127.0.0.1"
    assert config.port == 5000
    assert config.templates_dir.name == "templates"
    assert config.chart_js_path.parts[-3:] == (
        "vendor",
        "chart.js",
        "chart.umd.js",
    )


@pytest.mark.parametrize(
    "host", ["0.0.0.0", "::", "192.168.1.10", "example.com", ""]
)
def test_config_rejects_non_loopback_hosts(host):
    with pytest.raises(ConfigError):
        AppConfig(host=host)


def test_config_accepts_loopback_aliases():
    assert AppConfig(host=" localhost ").host == "localhost"
    assert AppConfig(host="::1").host == "::1"


@pytest.mark.parametrize("port", [0, 80, 1023, 65536, -1, True, "5000"])
def test_config_rejects_invalid_ports(port):
    with pytest.raises(ConfigError):
        AppConfig(port=port)


def test_config_from_env_reads_limited_overrides(tmp_path):
    data_dir = tmp_path / "runtime"
    config = AppConfig.from_env(
        {
            "WIFI_GUARDIAN_BASE_DIR": str(tmp_path),
            "WIFI_GUARDIAN_DATA_DIR": str(data_dir),
            "WIFI_GUARDIAN_PORT": "5050",
            "WIFI_GUARDIAN_MONITOR_INTERVAL_SECONDS": "15",
        }
    )
    assert config.base_dir == tmp_path.resolve()
    assert config.data_dir == data_dir.resolve()
    assert config.host == "127.0.0.1"
    assert config.port == 5050
    assert config.monitor_interval_seconds == 15


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"WIFI_GUARDIAN_PORT": "abc"}, "bilangan bulat"),
        ({"WIFI_GUARDIAN_PORT": "80"}, "minimal 1024"),
        ({"WIFI_GUARDIAN_HOST": "0.0.0.0"}, "loopback"),
        ({"WIFI_GUARDIAN_MONITOR_INTERVAL_SECONDS": "0"}, "minimal"),
    ],
)
def test_config_from_env_rejects_unsafe_values(env, message):
    with pytest.raises(ConfigError, match=message):
        AppConfig.from_env(env)


def test_ensure_runtime_dirs_stays_inside_project_data(tmp_path):
    config = AppConfig(base_dir=tmp_path, data_dir=tmp_path / "data")
    directories = config.ensure_runtime_dirs()

    assert directories == (
        (tmp_path / "data").resolve(),
        (tmp_path / "data" / "uploads").resolve(),
        (tmp_path / "data" / "reports").resolve(),
    )
    assert all(path.is_dir() for path in directories)
