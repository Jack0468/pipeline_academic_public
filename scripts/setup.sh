#!/usr/bin/env bash
# One-command macOS/Linux setup for pipeline_academic.
# Installs uv if needed, creates a Python 3.12 .venv, installs core packages, and runs the setup wizard.

set -euo pipefail

fail() {
    echo "" >&2
    echo "FAIL $1" >&2
    echo "See docs/SETUP.md ('Manual setup') to finish this step by hand." >&2
    exit 1
}

find_uv() {
    if command -v uv >/dev/null 2>&1; then
        command -v uv
        return 0
    fi
    if [ -x "${HOME}/.local/bin/uv" ]; then
        echo "${HOME}/.local/bin/uv"
        return 0
    fi
    if [ -x "${HOME}/.cargo/bin/uv" ]; then
        echo "${HOME}/.cargo/bin/uv"
        return 0
    fi
    return 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

echo "pipeline_academic setup (macOS/Linux)"
echo "Repository folder: ${REPO_ROOT}"
echo ""

echo "Step 1: Checking for uv..."
UV_BIN=""
if UV_BIN="$(find_uv)"; then
    echo "  ok uv is ready (${UV_BIN})"
else
    echo "uv is a small installer that fetches Python 3.12 and this project's packages for you."
    printf "Install uv now from astral.sh? [Y/n]: "
    read -r reply || reply=""
    case "${reply}" in
        ""|[Yy]|[Yy][Ee][Ss]) ;;
        *) fail "Setup stopped because uv was not installed." ;;
    esac
    if ! command -v curl >/dev/null 2>&1; then
        fail "curl is required to install uv automatically."
    fi
    echo "Installing uv..."
    if ! curl -LsSf https://astral.sh/uv/install.sh | sh; then
        fail "Could not install uv."
    fi
    export PATH="${HOME}/.local/bin:${PATH}"
    UV_BIN="$(find_uv)" || fail "uv installed, but the uv binary was not found on PATH or in ~/.local/bin."
    echo "  ok uv is ready (${UV_BIN})"
fi

echo ""
echo "Step 2: Preparing Python 3.12 environment (.venv)..."
VENV_DIR="${REPO_ROOT}/.venv"
VENV_PYTHON="${VENV_DIR}/bin/python"
if [ ! -x "${VENV_PYTHON}" ]; then
    "${UV_BIN}" venv --python 3.12 "${VENV_DIR}" || fail "Could not create the Python 3.12 virtual environment."
    echo "  ok created .venv"
else
    echo "  ok using existing .venv"
fi

echo ""
echo "Step 3: Installing core pipeline_academic packages..."
"${UV_BIN}" pip install --python "${VENV_PYTHON}" -e . || fail "Could not install pipeline_academic into .venv."
echo "  ok core packages installed."
echo "  Add optional extras later if you need them:"
echo "    uv pip install --python .venv/bin/python -e '.[ai]'      (Gemini API SDK)"
echo "    uv pip install --python .venv/bin/python -e '.[google]'  (Google Calendar sync)"
echo "    uv pip install --python .venv/bin/python -e '.[canvas]'  (Canvas sync and unit outlines)"
echo "    uv pip install --python .venv/bin/python -e '.[pdf]'     (printed handbook and notes sheet; PyMuPDF, AGPL-3.0)"

echo ""
echo "Step 4: Starting the guided setup wizard..."
"${VENV_PYTHON}" "${REPO_ROOT}/scripts/pipeline.py" init || fail "The setup wizard did not finish."

echo ""
echo "ok Setup complete."
