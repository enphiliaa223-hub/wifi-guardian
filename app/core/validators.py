"""Validasi keselamatan untuk lingkup jaringan WiFi Guardian.

Modul ini adalah lapisan pertahanan pertama yang memastikan fitur aktif
hanya dapat diarahkan ke subnet rumah privat yang diotorisasi secara
eksplisit. Modul ini tidak melakukan akses jaringan apa pun.
"""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Network, ip_address, ip_network

# Jumlah alamat IPv4 maksimum (termasuk network dan broadcast) untuk satu
# otorisasi pemindaian host aktif. /24 = 256 alamat.
MAX_ACTIVE_DISCOVERY_HOSTS = 256

# Hanya tiga blok IPv4 privat RFC 1918 yang dianggap sebagai subnet rumah.
_HOME_NETWORKS: tuple[IPv4Network, ...] = (
    IPv4Network("10.0.0.0/8"),
    IPv4Network("172.16.0.0/12"),
    IPv4Network("192.168.0.0/16"),
)


class SafetyError(ValueError):
    """Kesalahan validasi yang berkaitan dengan batas keselamatan."""


def parse_ipv4_cidr(value: str | IPv4Network) -> IPv4Network:
    """Mengubah teks CIDR IPv4 menjadi IPv4Network tanpa bit host.

    Bit host pada alamat jaringan ditolak agar pengguna memakai notasi yang
    benar, misalnya ``192.168.1.0/24`` dan bukan ``192.168.1.10/24``.
    """

    if isinstance(value, IPv4Network):
        return value

    text = str(value or "").strip()
    if not text:
        raise SafetyError("Subnet CIDR wajib diisi.")

    try:
        network = ip_network(text, strict=True)
    except ValueError as exc:
        raise SafetyError(
            "Format CIDR tidak valid. Gunakan alamat jaringan tanpa bit host, "
            "misalnya 192.168.1.0/24."
        ) from exc

    if not isinstance(network, IPv4Network):
        raise SafetyError("Hanya subnet IPv4 yang didukung untuk fitur ini.")

    return network


def is_private_home_network(network: IPv4Network) -> bool:
    """Mengembalikan True hanya untuk subnet di dalam ruang alamat RFC 1918."""

    return any(network.subnet_of(home) for home in _HOME_NETWORKS)


def validate_authorized_subnet(
    value: str | IPv4Network,
    *,
    interface_subnet: str | IPv4Network | None = None,
    max_hosts: int = MAX_ACTIVE_DISCOVERY_HOSTS,
) -> IPv4Network:
    """Memvalidasi subnet rumah yang diotorisasi pengguna.

    Aturan:
    - wajib IPv4 dengan notasi CIDR yang benar;
    - harus berada di ruang privat RFC 1918;
    - jumlah alamat tidak boleh melebihi ``max_hosts``;
    - jika ``interface_subnet`` diberikan, subnet harus berada di dalam
      subnet antarmuka lokal tersebut.
    """

    network = parse_ipv4_cidr(value)

    if not is_private_home_network(network):
        raise SafetyError(
            "Hanya subnet IPv4 privat rumah (10.0.0.0/8, 172.16.0.0/12, "
            "atau 192.168.0.0/16) yang boleh diotorisasi."
        )

    if max_hosts < 2 or network.num_addresses > max_hosts:
        raise SafetyError(
            "Subnet terlalu luas untuk pemindaian aktif. "
            f"Maksimal {max_hosts} alamat."
        )

    if interface_subnet is not None:
        local = parse_ipv4_cidr(interface_subnet)
        if not network.subnet_of(local):
            raise SafetyError(
                "Subnet terotorisasi harus berada di dalam subnet antarmuka "
                f"lokal ({local})."
            )

    return network


def validate_target_ip(
    value: str | IPv4Address,
    authorized_subnet: str | IPv4Network,
) -> IPv4Address:
    """Memastikan satu alamat target berada di subnet yang sudah diotorisasi."""

    text = str(value or "").strip()
    if not text:
        raise SafetyError("Alamat IP target wajib diisi.")

    try:
        address = ip_address(text)
    except ValueError as exc:
        raise SafetyError("Alamat IP target tidak valid.") from exc

    if not isinstance(address, IPv4Address):
        raise SafetyError("Hanya alamat IPv4 yang didukung untuk fitur ini.")

    network = validate_authorized_subnet(authorized_subnet)

    if address not in network:
        raise SafetyError("Alamat target berada di luar subnet yang diotorisasi.")

    if network.prefixlen <= 30 and address in (
        network.network_address,
        network.broadcast_address,
    ):
        raise SafetyError("Alamat jaringan atau broadcast bukan target host yang valid.")

    return address
