#!/usr/bin/env python3
"""Generate deterministic synthetic fixtures for offline SBOM & vulnerability matching validation."""

import json
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CASES_DIR = BASE_DIR / "cases"


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    if CASES_DIR.exists():
        shutil.rmtree(CASES_DIR)
    CASES_DIR.mkdir(parents=True, exist_ok=True)

    # C01: Python vulnerable (requests 2.25.0)
    write_text(
        CASES_DIR / "C01_python_vuln" / "requirements.txt",
        "requests==2.25.0\n",
    )

    # C02: Node.js transitive vulnerable (lodash 4.17.15)
    c02_lock = {
        "name": "synthetic-municipal-portal-helper",
        "version": "1.0.0",
        "lockfileVersion": 3,
        "requires": True,
        "packages": {
            "": {
                "name": "synthetic-municipal-portal-helper",
                "version": "1.0.0",
                "dependencies": {"synthetic-wrapper": "^1.0.0"},
            },
            "node_modules/synthetic-wrapper": {
                "version": "1.0.0",
                "dependencies": {"lodash": "4.17.15"},
            },
            "node_modules/lodash": {
                "version": "4.17.15",
            },
        },
    }
    write_text(
        CASES_DIR / "C02_node_transitive_vuln" / "package-lock.json",
        json.dumps(c02_lock, indent=2) + "\n",
    )

    # C03: Debian 11 vulnerable dpkg status (openssl 1.1.1k-1)
    write_text(
        CASES_DIR / "C03_os_dpkg_vuln" / "etc" / "os-release",
        'PRETTY_NAME="Debian GNU/Linux 11 (bullseye)"\n'
        'NAME="Debian GNU/Linux"\n'
        'VERSION_ID="11"\n'
        'VERSION="11 (bullseye)"\n'
        'ID=debian\n',
    )
    write_text(
        CASES_DIR / "C03_os_dpkg_vuln" / "var" / "lib" / "dpkg" / "status",
        "Package: openssl\n"
        "Status: install ok installed\n"
        "Priority: optional\n"
        "Section: utils\n"
        "Architecture: amd64\n"
        "Source: openssl\n"
        "Version: 1.1.1k-1\n"
        "Description: Secure Sockets Layer toolkit - cryptographic utility\n\n",
    )

    # C04: Mixed multi-ecosystem vulnerable (Python urllib3 1.26.4 + Node.js minimist 1.2.5)
    write_text(
        CASES_DIR / "C04_mixed_multi_vuln" / "requirements.txt",
        "urllib3==1.26.4\n",
    )
    c04_lock = {
        "name": "synthetic-mixed-app",
        "version": "1.0.0",
        "lockfileVersion": 3,
        "requires": True,
        "packages": {
            "": {
                "name": "synthetic-mixed-app",
                "version": "1.0.0",
                "dependencies": {"minimist": "1.2.5"},
            },
            "node_modules/minimist": {
                "version": "1.2.5",
            },
        },
    }
    write_text(
        CASES_DIR / "C04_mixed_multi_vuln" / "package-lock.json",
        json.dumps(c04_lock, indent=2) + "\n",
    )

    # C05: Python clean (urllib3 2.6.3)
    write_text(
        CASES_DIR / "C05_python_clean" / "requirements.txt",
        "urllib3==2.6.3\n",
    )

    # C06: Node.js clean (minimist 1.2.8)
    c06_lock = {
        "name": "synthetic-node-clean",
        "version": "1.0.0",
        "lockfileVersion": 3,
        "requires": True,
        "packages": {
            "": {
                "name": "synthetic-node-clean",
                "version": "1.0.0",
                "dependencies": {"minimist": "1.2.8"},
            },
            "node_modules/minimist": {
                "version": "1.2.8",
            },
        },
    }
    write_text(
        CASES_DIR / "C06_node_clean" / "package-lock.json",
        json.dumps(c06_lock, indent=2) + "\n",
    )

    # C07: Debian 12 clean minimal dpkg status (base-files 12.4+deb12u8)
    write_text(
        CASES_DIR / "C07_os_dpkg_clean" / "etc" / "os-release",
        'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\n'
        'NAME="Debian GNU/Linux"\n'
        'VERSION_ID="12"\n'
        'VERSION="12 (bookworm)"\n'
        'ID=debian\n',
    )
    write_text(
        CASES_DIR / "C07_os_dpkg_clean" / "var" / "lib" / "dpkg" / "status",
        "Package: base-files\n"
        "Status: install ok installed\n"
        "Priority: required\n"
        "Section: admin\n"
        "Architecture: amd64\n"
        "Source: base-files\n"
        "Version: 12.4+deb12u8\n"
        "Description: Debian base system miscellaneous files\n\n",
    )

    # C08: Opaque vendor binary with no package metadata
    write_text(
        CASES_DIR / "C08_vendor_opaque_binary" / "README.txt",
        "Synthetic opaque vendor module without SBOM or package manifest.\n",
    )
    (CASES_DIR / "C08_vendor_opaque_binary" / "vendor-module.bin").write_bytes(
        b"\x7fELF\x02\x01\x01\x00" + b"SYNTHETIC_OPAQUE_BINARY_PAYLOAD_NO_METADATA\x00"
    )

    print(f"Generated 8 synthetic cases under {CASES_DIR}")


if __name__ == "__main__":
    main()
