.PHONY: bootstrap-switch switch-probe game-deps check

bootstrap-switch:
	python3 scripts/bootstrap_switch.py

switch-probe:
	python3 scripts/build_switch_probe.py

game-deps:
	git submodule update --init --recursive --depth 1

check:
	python3 -m unittest discover -s tests -v
	git diff --check
	git diff --cached --check
