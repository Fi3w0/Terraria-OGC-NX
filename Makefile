.PHONY: bootstrap-switch bootstrap-managed switch-probe managed-probe game-deps check check-managed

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
