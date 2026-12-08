---
name: mcp-for-blender
description: >-
  Control Blender 3D scenes, modeling, materials, lighting, and rendering through an LLM via the mcp-for-blender (formerly blender-mcp) MCP server and addon.
  Use when setting up Blender MCP integration or prompting 3D asset creation, scene layout, and renders in Blender.
---

# MCP for Blender Skill

Reference: https://github.com/ahujasid/mcp-for-blender

## Setup (Windows / macOS / Linux)
The official PyPI package is `mcp-for-blender` (replaces legacy `blender-mcp`, though `uvx blender-mcp` still works).

### Quick Install
- **Windows (PowerShell)**:
  ```powershell
  irm https://www.mcp-for-blender.com/install.ps1 | iex
  ```
- **Manual via `uv`**:
  ```powershell
  winget install --id=astral-sh.uv -e
  uvx mcp-for-blender setup
  ```
The installer detects supported MCP clients (Antigravity, Claude Desktop, Claude Code, Cursor, VS Code, Codex, Windsurf), registers the `blender` MCP server, and installs + enables the Blender addon.

## Workflow
1. Fully restart your AI client after setup.
2. Open **Blender** — the addon automatically starts its local socket server (check the BlenderN-panel **BlenderMCP** tab if you need to toggle it).
3. Inspect the current scene before editing (`get_scene_info`), then build/modify objects, materials, cameras, and lighting iteratively.
4. Use viewport screenshots / renders to verify composition, lighting, and framing before final output.
