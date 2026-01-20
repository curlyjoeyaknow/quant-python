# QuantBot TUI

A Terminal User Interface wrapper for the Backtesting Platform CLI, built with [huh](https://github.com/charmbracelet/huh).

## Overview

This is a minimal Go wrapper that provides an interactive TUI for running backtests without needing to remember complex command-line arguments. It shells out to your existing TypeScript/Python CLI commands.

## Features

- **Main Menu**: Run / Resume / Presets / Exit
- **Run Flow**: Interactive wizard to pick task → time range → caller group → confirm
- **Preset Management**: Save and load frequently used configurations
- **Command Execution**: Executes your existing CLI commands and shows results

## Installation

```bash
cd quantbot-tui
go mod download
go build -o quantbot-tui
```

## Quick Start

1. **Build the binary:**
   ```bash
   make build
   # or
   go build -o quantbot-tui .
   ```

2. **Run the TUI:**
   ```bash
   ./quantbot-tui
   ```

3. **Follow the interactive prompts:**
   - Select "Run" from the main menu
   - Choose whether to load a preset or create new configuration
   - Fill in task, time range, and caller group
   - Optionally save as preset
   - Confirm and execute

## Usage

The TUI provides a simple workflow:

1. **Main Menu** → Choose Run / Resume / Presets / Exit
2. **Run Flow** → Interactive wizard:
   - Load preset (optional) or manual entry
   - Select task (Backtest / Replay / Query Results)
   - Enter time range (e.g., `2024-01-01:2024-12-31`)
   - Enter caller group (optional)
   - Save as preset (optional)
   - Confirm and execute

3. **Presets** → Manage saved configurations:
   - List all presets
   - Save current configuration
   - Delete presets

## Configuration

Presets are stored in `~/.config/quantbot/` as JSON files.

## Project Structure

```
quantbot-tui/
├── main.go                 # Entry point
├── internal/
│   ├── app/               # Application initialization
│   ├── menu/              # Main menu logic
│   ├── run/               # Run flow wizard
│   ├── presets/           # Preset management
│   └── config/            # Configuration types
└── go.mod                 # Go dependencies
```

## Development

This is a Phase 1 MVP focused on:
- ✅ Main menu with basic navigation
- ✅ Run wizard flow
- ✅ Preset save/load
- ✅ Command execution wrapper
- 🔄 Resume functionality (coming soon)
- 🔄 Enhanced preset management (coming soon)

## Integration

The TUI calls your existing CLI commands via:
- `pnpm --filter @backtesting-platform/cli exec backtest <command>`

You can modify `internal/run/runner.go` to adjust how commands are constructed and executed.

