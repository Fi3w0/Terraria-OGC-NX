.PHONY: bootstrap-switch bootstrap-managed switch-probe managed-probe game-deps check check-managed switch-game check-game check-health-bars check-storage-space check-repository

DOTNET := .tools/dotnet/dotnet

bootstrap-switch:
	python3 scripts/bootstrap_switch.py

bootstrap-managed:
	git submodule update --init --depth 1 -- external/mono-nx
	python3 scripts/bootstrap_managed.py

switch-probe:
	python3 scripts/build_switch_probe.py

managed-probe:
	python3 scripts/build_managed_probe.py

game-deps:
	git submodule update --init --recursive --depth 1 -- external/FNA external/FNA3D external/FAudio external/SDL

check:
	python3 -m unittest discover -s tests -v
	git diff --check
	git diff --cached --check

check-managed:
	DOTNET_CLI_TELEMETRY_OPTOUT=1 $(DOTNET) build platform/switch/managed-probe/ManagedProbe.csproj -c Release --nologo
	$(DOTNET) platform/switch/managed-probe/bin/Release/net9.0/TerrariaFnaProbe.dll --verify-managed
	DOTNET_CLI_TELEMETRY_OPTOUT=1 $(DOTNET) build tools/asset-inspect/XnbInspect.csproj -c Release --nologo
	$(DOTNET) tools/asset-inspect/bin/Release/net9.0/XnbInspect.dll --self-test

# Asset-free console-1.00 (patched) game; content and gameplay verification remain separate.
switch-game:
	python3 scripts/build_managed_probe.py --game

check-game:
	DOTNET_CLI_TELEMETRY_OPTOUT=1 $(DOTNET) restore platform/switch/game/Terraria.Switch.csproj --locked-mode
	DOTNET_CLI_TELEMETRY_OPTOUT=1 $(DOTNET) build platform/switch/game/Terraria.Switch.csproj -c Release --nologo --no-restore
	$(DOTNET) platform/switch/game/bin/Release/net9.0/TerrariaOGC.Switch.dll --verify-managed
	python3 tests/check_aot_layout.py

# Optional host GPU check; needs CMake, SDL2 development files and a display.
check-health-bars:
	python3 tests/check_health_bars.py

# Optional host check of the real native/managed SD-space bridge.
check-storage-space:
	python3 tests/check_storage_space.py

check-repository:
	python3 scripts/check_repository.py
