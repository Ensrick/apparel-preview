#!/usr/bin/env python3
"""Offline verification of Apparel Preview's Skyrim hook sites.

This tool does not load Skyrim or a plugin.  It resolves the Address Library
IDs used by VersionCheck.cpp against one database, maps their RVAs into the
matching PE image, and proves that each caller contains the expected direct
call.  The worn-pass check also proves the visitor-vtable anchor that
distinguishes the real worn pass from the checker's call to the same callee.

Only Python's standard library is used so the evidence is reproducible on a
clean Windows machine.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path


EXPECTED_VERSION = (1, 7, 104, 0)
SCAN_WINDOW = 0x1000
ANCHOR_LOOKBACK = 0x60


@dataclass(frozen=True)
class Site:
    name: str
    caller_id: int
    callee_id: int
    expected_offset: int
    anchor_id: int | None = None


SITES = (
    Site("worn-pass", 24725, 16096, 0x1EF, 195851),
    Site("worn-mask", 24724, 16044, 0x80),
    Site("apply-addon", 24736, 17792, 0x302),
    Site("hover-tracker", 51897, 16004, 0x22C),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


class AddressLibraryV5:
    HEADER_SIZE = 96

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = path.read_bytes()
        if len(self.data) < self.HEADER_SIZE:
            raise ValueError("address library is shorter than the v5 header")
        self.format = struct.unpack_from("<I", self.data, 0)[0]
        self.version = struct.unpack_from("<4I", self.data, 4)
        self.module = self.data[20:84].split(b"\0", 1)[0].decode("ascii", "strict")
        self.pointer_size, self.data_format, self.count = struct.unpack_from(
            "<3i", self.data, 84
        )
        expected_size = self.HEADER_SIZE + self.count * 4
        if self.format != 5:
            raise ValueError(f"expected Address Library format 5, found {self.format}")
        if self.pointer_size != 8 or self.data_format != 0:
            raise ValueError(
                f"unexpected v5 layout: pointer={self.pointer_size}, data={self.data_format}"
            )
        if self.count < 0 or len(self.data) != expected_size:
            raise ValueError(
                f"invalid dense table: count={self.count}, size={len(self.data)}, "
                f"expected={expected_size}"
            )

    def offset(self, address_id: int) -> int:
        if not 0 <= address_id < self.count:
            raise KeyError(f"Address Library id {address_id} is outside the dense table")
        value = struct.unpack_from("<I", self.data, self.HEADER_SIZE + address_id * 4)[0]
        if value == 0:
            raise KeyError(f"Address Library id {address_id} has no offset")
        return value


class PortableExecutable:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("executable has no DOS MZ header")
        pe_offset = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_offset : pe_offset + 4] != b"PE\0\0":
            raise ValueError("executable has no PE signature")
        section_count = struct.unpack_from("<H", self.data, pe_offset + 6)[0]
        optional_size = struct.unpack_from("<H", self.data, pe_offset + 20)[0]
        section_table = pe_offset + 24 + optional_size
        self.sections: list[tuple[str, int, int, int, int]] = []
        for index in range(section_count):
            cursor = section_table + index * 40
            name = self.data[cursor : cursor + 8].split(b"\0", 1)[0].decode(
                "ascii", "replace"
            )
            virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from(
                "<4I", self.data, cursor + 8
            )
            self.sections.append(
                (name, virtual_address, virtual_size, raw_size, raw_offset)
            )

    def file_offset(self, rva: int) -> int:
        for _name, virtual_address, virtual_size, raw_size, raw_offset in self.sections:
            if virtual_address <= rva < virtual_address + max(virtual_size, raw_size):
                return raw_offset + (rva - virtual_address)
        raise KeyError(f"RVA 0x{rva:X} is not in a PE section")

    def bytes_at(self, rva: int, count: int) -> bytes:
        start = self.file_offset(rva)
        return self.data[start : start + count]


def call_target(code: bytes, caller_rva: int, offset: int) -> int:
    displacement = struct.unpack_from("<i", code, offset + 1)[0]
    return caller_rva + offset + 5 + displacement


def has_anchor(code: bytes, caller_rva: int, call_offset: int, anchor_rva: int) -> bool:
    start = max(0, call_offset - ANCHOR_LOOKBACK)
    for offset in range(start, call_offset - 6):
        if (
            code[offset] in (0x48, 0x4C)
            and code[offset + 1] == 0x8D
            and code[offset + 2] & 0xC7 == 0x05
        ):
            displacement = struct.unpack_from("<i", code, offset + 3)[0]
            if caller_rva + offset + 7 + displacement == anchor_rva:
                return True
    return False


def matching_calls(
    image: PortableExecutable,
    caller_rva: int,
    callee_rva: int,
    anchor_rva: int | None,
) -> list[int]:
    code = image.bytes_at(caller_rva, SCAN_WINDOW)
    matches: list[int] = []
    padding = 0
    for offset in range(0, len(code) - 5):
        if code[offset] == 0xCC:
            padding += 1
            if padding >= 4:
                break
        else:
            padding = 0
        if code[offset] != 0xE8 or call_target(code, caller_rva, offset) != callee_rva:
            continue
        if anchor_rva is not None and not has_anchor(
            code, caller_rva, offset, anchor_rva
        ):
            continue
        matches.append(offset)
    return matches


def verify(exe_path: Path, library_path: Path) -> dict[str, object]:
    database = AddressLibraryV5(library_path)
    image = PortableExecutable(exe_path)
    errors: list[str] = []
    if database.version != EXPECTED_VERSION:
        errors.append(
            f"database runtime {database.version} does not equal {EXPECTED_VERSION}"
        )
    if database.module.casefold() != exe_path.name.casefold():
        errors.append(
            f"database module {database.module!r} does not match {exe_path.name!r}"
        )

    results: list[dict[str, object]] = []
    for site in SITES:
        caller_rva = database.offset(site.caller_id)
        callee_rva = database.offset(site.callee_id)
        anchor_rva = database.offset(site.anchor_id) if site.anchor_id is not None else None
        calls = matching_calls(image, caller_rva, callee_rva, anchor_rva)
        passed = calls == [site.expected_offset]
        if not passed:
            errors.append(
                f"{site.name}: expected [0x{site.expected_offset:X}], got "
                f"{[f'0x{value:X}' for value in calls]}"
            )
        results.append(
            {
                "name": site.name,
                "callerId": site.caller_id,
                "callerRva": f"0x{caller_rva:X}",
                "calleeId": site.callee_id,
                "calleeRva": f"0x{callee_rva:X}",
                "anchorId": site.anchor_id,
                "anchorRva": f"0x{anchor_rva:X}" if anchor_rva is not None else None,
                "matchingOffsets": [f"0x{value:X}" for value in calls],
                "expectedOffset": f"0x{site.expected_offset:X}",
                "passed": passed,
            }
        )

    return {
        "schemaVersion": 1,
        "runtime": ".".join(str(value) for value in database.version),
        "executable": str(exe_path.resolve()),
        "executableSha256": sha256(exe_path),
        "addressLibrary": str(library_path.resolve()),
        "addressLibrarySha256": sha256(library_path),
        "addressLibraryFormat": database.format,
        "addressLibraryEntryCount": database.count,
        "sites": results,
        "passed": not errors,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--address-library", required=True, type=Path)
    arguments = parser.parse_args()
    try:
        report = verify(arguments.exe, arguments.address_library)
    except (OSError, ValueError, KeyError, struct.error) as error:
        report = {"schemaVersion": 1, "passed": False, "errors": [str(error)]}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
