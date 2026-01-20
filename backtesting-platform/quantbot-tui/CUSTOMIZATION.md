# Customization Guide

## Command Execution

The TUI shells out to your existing CLI commands. To customize how commands are built and executed, edit `internal/run/runner.go`.

### Current Implementation

The `buildCommand()` function constructs commands based on the selected task:

```go
func (r *Runner) buildCommand(cfg config.RunConfig) *exec.Cmd {
    switch cfg.Task {
    case "backtest":
        cmd = exec.Command("pnpm", "--filter", "@backtesting-platform/cli", "exec", "backtest", "replay", "run", "--help")
    case "replay":
        args := []string{"--filter", "@backtesting-platform/cli", "exec", "backtest", "replay", "run"}
        if cfg.TimeRange != "" {
            args = append(args, cfg.TimeRange)
        }
        cmd = exec.Command("pnpm", args...)
    // ...
    }
}
```

### Customizing for Your CLI

1. **Update command paths**: Change `pnpm --filter @backtesting-platform/cli exec backtest` to match your actual CLI invocation.

2. **Add argument parsing**: Parse `cfg.TimeRange` and `cfg.CallerGroup` to build proper CLI flags:
   ```go
   if cfg.TimeRange != "" {
       // Parse "2024-01-01:2024-12-31" or "last-30d"
       start, end := parseTimeRange(cfg.TimeRange)
       args = append(args, "--from", start, "--to", end)
   }
   ```

3. **Handle different tasks**: Add cases for each task type your CLI supports.

4. **Environment setup**: Set environment variables if needed:
   ```go
   cmd.Env = append(os.Environ(), "BACKTEST_CONFIG=...")
   ```

## Preset Format

Presets are stored as JSON in `~/.config/quantbot/<name>.json`:

```json
{
  "task": "backtest",
  "timeRange": "2024-01-01:2024-12-31",
  "callerGroup": "my-group"
}
```

You can extend `config.RunConfig` to include additional fields:

```go
type RunConfig struct {
    Task        string `json:"task"`
    TimeRange   string `json:"timeRange"`
    CallerGroup string `json:"callerGroup,omitempty"`
    Strategy    string `json:"strategy,omitempty"`  // Add new fields
    // ...
}
```

## Adding New Menu Options

To add new menu options, edit `internal/menu/menu.go`:

1. Add option to the select:
   ```go
   huh.NewOption("New Option", "new-option"),
   ```

2. Add handler:
   ```go
   case "new-option":
       if err := m.handleNewOption(); err != nil {
           fmt.Fprintf(os.Stderr, "Error: %v\n", err)
       }
   ```

3. Implement handler method:
   ```go
   func (m *Menu) handleNewOption() error {
       // Your logic here
       return nil
   }
   ```

## Styling

`huh` uses `lipgloss` for styling. You can customize themes by passing a theme to forms:

```go
form := huh.NewForm(...).WithTheme(huh.ThemeDracula())
```

Available themes:
- `huh.ThemeCharm()` (default)
- `huh.ThemeDracula()`
- `huh.ThemeCatppuccin()`
- `huh.ThemeBase16()`
- `huh.ThemeDefault()`

