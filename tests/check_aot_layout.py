"""Cross-toolchain regression for a real Mono ARM64 method-table link overflow."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("aot_layout", ROOT / "scripts/aot_layout.py")
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)
devkit = ROOT / ".tools/devkitpro-root/opt/devkitpro"
tools = devkit / "devkitA64/bin"
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    module = folder / "module.s"
    module.write_text('''.text
.global _start
_start: ret
.section .data.rel.ro,"aw"
.type method_addresses,@object
method_addresses: bl _start
method_addresses_end:
''')
    padding = folder / "padding.s"
    padding.write_text('.text\n.space 0x8000000\n')
    for source in (module, padding):
        subprocess.run([tools / "aarch64-none-elf-as", source, "-o", source.with_suffix(".o")], check=True)
    command = [tools / "aarch64-none-elf-ld", "-T", devkit / "libnx/switch.ld",
               module.with_suffix(".o"), padding.with_suffix(".o"), "-o", folder / "test.elf"]
    failed = subprocess.run(command, capture_output=True, text=True)
    if failed.returncode == 0 or "R_AARCH64_CALL26" not in failed.stderr:
        raise SystemExit("Regression fixture did not reproduce the original CALL26 overflow")
    layout.place_method_table(module.with_suffix(".o"), devkit)
    subprocess.run(command, check=True)
    # The table must resolve directly to code, rather than requiring a distant veneer.
    symbols = subprocess.check_output([tools / "aarch64-none-elf-nm", "--format=posix", folder / "test.elf"], text=True)
    values = {line.split()[0]: int(line.split()[2], 16) for line in symbols.splitlines() if len(line.split()) >= 3}
    if abs(values["method_addresses"] - values["_start"]) >= 128:
        raise SystemExit("Method-address table is not adjacent to its input module's code")
    # Unknown mixed data must be rejected, not moved into a code segment.
    module.write_text(module.read_text() + '.long 123\n')
    subprocess.run([tools / "aarch64-none-elf-as", module, "-o", module.with_suffix(".o")], check=True)
    try:
        layout.place_method_table(module.with_suffix(".o"), devkit)
    except ValueError:
        pass
    else:
        raise SystemExit("Unexpected data after method_addresses_end was accepted")
print("Mono method-table overflow reproduced, corrected and mixed-data rejection verified.")
