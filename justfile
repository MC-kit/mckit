# Examples: msgspec

# Disable showing recipe lines before execution.
set quiet

# Enable unstable features.
set unstable

# Configure the shell for Windows.
set windows-shell := ["pwsh.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command"]

# We don't want to install any dev dependencies by default.
# export UV_NO_DEV := "true"

alias t := test
alias c := check
set dotenv-load

default_python := "3.15"
export TITLE := `uv version`
export VERSION := `uv version --short`
log := "warn"
export JUST_LOG := log
export HOST := "$(hostname)"

@_default:
    just --list

# show version
[group('dev')]
@version:
    uv version

# create venv, if not exists
[group('dev')]
@venv *args=f"--python {{default_python}}":
    {{ if path_exists(".venv") == "true" { "echo '.venv already exists'" } else { "uv venv " + args } }}

# build package
[group('dev')]
@build: venv
    git submodule update --init --recursive --depth 1
    uv build

# check distribution with twine
[group('dev')]
@check-dist: build
    uvx twine check dist/*

# platform-specific clean commands
_clean_windows := "Remove-Item -Recurse -Force -ErrorAction SilentlyContinue .cache,.eggs,.mypy_cache,.pytest_cache,.ruff_cache,.venv,_build,build,dist,docs/_build,htmlcov; Get-ChildItem -Recurse -Directory -Filter __pycache__ -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue; Get-ChildItem src/mckit -Recurse -File -Include *.so,*.so.*,*.dll,*.dylib -Force -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue; Get-ChildItem -Recurse -File -Filter *.puml -Force -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue"
_clean_unix := 'rm -rf .cache .eggs .mypy_cache .pytest_cache .ruff_cache .venv _build build dist docs/_build htmlcov; find . -type d -name __pycache__ -prune -exec rm -rf {} +; find src/mckit -type f \( -name "*.so" -o -name "*.so.*" -o -name "*.dll" -o -name "*.dylib" \) -delete; find . -type f -name "*.puml" -delete'

# clean reproducible files
[group('dev')]
@clean:
    {{ if os_family() == "windows" { _clean_windows } else { _clean_unix } }}

# install package
[group('dev')]
@install: build
    uv sync   

# clean build
[group('dev')]
@reinstall: clean install

# Check style and test
[group('dev')]
@check: prek test

# Check style includeing mypy and pylint and test
[group('dev')]
@check-full: check ty pyright pyrefly pylint

# Bump project version
[group('dev')]
@bump *args="patch":
    uv version --bump {{ args }}
    git commit -m "bump: version $(uv version)" pyproject.toml uv.lock 

# update tools
[group('dev')]
@up-tools:
    prek autoupdate
    prek run -a 

# update dependencies
[group('dev')]
@up:
    uv sync --upgrade --all-extras
    prek run -a 
    pytest

# show dependencies
[group('dev')]
@tree *args:
    uv tree --outdated {{ args }}

# run pyupgrade
[group('dev')]
@pyupgrade *args="--py314-plus":
    uvx pyupgrade {{ args }}  # presumably, code is updated by ruff, just to check occasionally

# test up to the first fail
[group('test')]
@test-ff *args:
    uv run --no-dev --group test pytest -x {{ args }}

# test with clean cache
[group('test')]
@test-cache-clear *args:
    uv run --no-dev --group test pytest --cache-clear {{ args }}

# test fast
[group('test')]
@test-fast *args:
    uv run --no-dev --group test pytest -m "not slow" {{ args }}

# run all the tests
[group('test')]
@test *args:
    uv run --no-dev --group test pytest {{ args }}

# run documentation tests
[group('test')]
@xdoctest *args:
    uv run --no-dev --group test xdoctest --silent -c all -m mckit {{ args }}

# create coverage data
[group('test')]
@coverage:
    uv run --no-dev --group test pytest --cov --cov-report=term-missing:skip-covered

# coverage to html
[group('test')]
@coverage-html:
    -uv run --no-dev --group test pytest --cov --cov-report html:htmlcov
    open htmlcov/index.html

# check correct typing at runtime
[group('test')]
@typeguard *args:
    uv run --no-dev --group test --group typeguard pytest --typeguard-packages=src {{ args }}

# create local benchmark baseline
[group('test')]
@benchmark-baseline:
    uv run --no-dev --group test pytest benchmarks -n0 --benchmark-enable --benchmark-json=.cache/benchmarks/baseline.json

# compare benchmark with local baseline
[group('test')]
@benchmark-compare:
    uv run --no-dev --group test pytest benchmarks -n0 --benchmark-enable --benchmark-json=.cache/benchmarks/current.json
    uv run python tools/compare_benchmarks.py --baseline .cache/benchmarks/baseline.json --current .cache/benchmarks/current.json --output benchmarks/reports/{{ HOST }}.md --threshold 15
    uv run python tools/check_regressions.py --baseline .cache/benchmarks/baseline.json --current .cache/benchmarks/current.json --threshold 20 --sigma 3

# ruff check and format
[group('style')]
@ruff:
    ruff check --fix src tests
    ruff format src tests

# Run prek on all files
[group('style')]
@prek:
    uv run --no-dev --group prek prek run --show-diff-on-failure --color=always --all-files

# Run mypy
[group('style')]
@mypy:
    uv run --no-dev --group mypy mypy src tests docs/source/conf.py

[group('style')]
@pylint:
    uv run --no-dev --group pylint pylint --recursive=y --output-format colorized src tests

# Check typing with ty
[group('style')]
@ty:
    uv run --no-dev --group ty ty check

[group('style')]
@pyright:
    basedpyright

[group('style')]
@pyrefly *args="check":
    pyrefly {{ args }}

# Draw UML diagrams
[group('style')]
@pyreverse:
    uv run --no-dev --group pylint pyreverse --project mckit-nuclides --colorized --output puml --output-directory .pyreverse --ignore data --source-roots src/**/*.py

# Find code duplicates
[group('style')]
@symilar:
    uv run --no-dev --group pylint symilar src/**/*.py

# Check rst-texts
[group('docs')]
@rstcheck:
    uv run --no-dev --group docs rstcheck --recursive *.rst docs

# build documentation
[group('docs')]
@docs-build: rstcheck
    uv run --no-dev --group docs sphinx-build docs/source docs/_build

# browse and edit documentation with auto build
[group('docs')]
@docs:
    uv run --no-dev --group docs --group docs sphinx-autobuild --open-browser docs/source docs/_build
