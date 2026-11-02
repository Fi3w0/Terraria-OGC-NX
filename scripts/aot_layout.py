"""Keep Mono ARM64 relative method-address tables adjacent to their code.

The pinned compiler emits a table of BL encodings in .data.rel.ro. The stock
Switch linker script puts that after all text/rodata, which can exceed CALL26's
128 MiB reach. Only an exact, symbol-bounded method table may be relocated.
"""
import re
import subprocess


def place_method_table(obj, devkit):
    objdump = devkit / "devkitA64/bin/aarch64-none-elf-objdump"
    objcopy = devkit / "devkitA64/bin/aarch64-none-elf-objcopy"
    sections = subprocess.check_output([objdump, "-h", obj], text=True)
    match = re.search(r"^\s*\d+ \.data\.rel\.ro\s+([0-9a-fA-F]+)\s", sections, re.MULTILINE)
    if not match:
        raise ValueError(f"Expected Mono method-address section in {obj}")
    size = int(match[1], 16)
    symbols = subprocess.check_output([objdump, "-t", obj], text=True)
    bounds = {}
    for line in symbols.splitlines():
        words = line.split()
        if len(words) >= 5 and words[-1] in ("method_addresses", "method_addresses_end") and ".data.rel.ro" in words:
            bounds[words[-1]] = int(words[0], 16)
    if bounds != {"method_addresses": 0, "method_addresses_end": size}:
        raise ValueError(f"Refusing to relocate a section that is not exactly Mono's method-address table: {obj}")
    # .text.* is grouped with each input object's .text by the pinned switch.ld.
    subprocess.run([objcopy, "--rename-section",
                    ".data.rel.ro=.text.mono_method_addresses,alloc,load,readonly,code,contents", obj], check=True)
