# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for the Kruboo MCP connector (mcp_server.py): a single small
# executable that lets Claude Desktop, Claude Code, Cursor, etc. drive the avatar.
#
# Build in its own virtual environment (the MCP SDK's dependencies conflict with
# the backend's pinned FastAPI), from inside python_backend/:
#   pip install -r requirements_mcp.txt pyinstaller
#   pyinstaller --noconfirm mcp_server.spec
# Output: dist/kruboo_mcp (kruboo_mcp.exe on Windows)

from PyInstaller.utils.hooks import collect_all

# mcp.cli needs the optional `typer` package and isn't used by the connector.
datas, binaries, hiddenimports = collect_all('mcp', filter_submodules=lambda name: not name.startswith('mcp.cli'))

a = Analysis(
    ['mcp_server.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=['tkinter'],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='kruboo_mcp',
    console=True,  # the MCP stdio transport needs a console process
    strip=False,
    upx=False,
)
