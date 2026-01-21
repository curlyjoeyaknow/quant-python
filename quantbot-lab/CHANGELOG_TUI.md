# TUI Feature Changelog

## Version 1.1.0 - Interactive Dashboard (2026-01-21)

### 🎉 Major New Feature: Text User Interface (TUI)

A comprehensive interactive terminal-based dashboard has been added to QuantBot Lab, providing real-time monitoring and visualization capabilities.

### ✨ New Features

#### Dashboard Screen
- **System Overview**: Real-time metrics showing total runs, active runs, completed, and failed
- **Recent Runs**: Table displaying the last 10 backtest runs with status and performance
- **Recent Optimizations**: Overview of optimization runs with phase tracking
- **Auto-refresh**: Automatic data updates for live monitoring

#### Runs List Screen
- **Comprehensive List**: View all backtest runs with filtering by status
- **Status Filters**: All, Running, Complete, Failed
- **Detailed View**: Click any run to see:
  - Complete run specification
  - Time range and universe details
  - Performance metrics (returns, Sharpe, drawdown)
  - Result artifacts with fingerprints
- **Interactive Selection**: Click rows to view details in side panel

#### Leaderboard Screen
- **Champions Ranking**: Top 50 optimization champions sorted by performance
- **Trials Ranking**: Top 50 optimization trials with full metrics
- **Multiple Sort Options**:
  - Robust Score (default)
  - Test Return
  - Sharpe Ratio
  - Win Rate
- **Gate Filtering**: Toggle to show only trials that passed parameter gates
- **Detailed Metrics**: Click any champion/trial for:
  - Full parameter sets
  - Stress lane validation results
  - Island statistics
  - Gate failure reasons

#### Optimization Monitor Screen
- **Live Progress Tracking**: Real-time monitoring of active optimization runs
- **5-Phase Progress Bars**:
  1. Discovery (Random search + walk-forward)
  2. Clustering (Parameter islands)
  3. Champion Selection (Best from each island)
  4. Stress Validation (Testing across stress lanes)
  5. Final Selection (Maximin winner)
- **Live Metrics Dashboard**:
  - Total trials completed
  - Passing rate with percentage
  - Number of islands and champions
  - Best and average scores
- **Recent Trials Stream**: Real-time feed of latest trial results
- **Auto-Refresh**: Configurable 5-second refresh interval
- **Manual Controls**: Toggle auto-refresh on/off, manual refresh button

### 🎨 Custom Widgets

New reusable UI components:
- `MetricCard`: Display metrics with labels and values
- `PhaseProgress`: Progress bars for optimization phases
- `SparklineWidget`: ASCII sparkline charts
- `MetricDisplay`: Metrics with trend indicators
- `StatusIndicator`: Color-coded status display
- `TimerWidget`: Elapsed time display
- `ProgressCard`: Progress with multiple metrics
- `InfoPanel`: Key-value information display

### 🎯 Utility Functions

Comprehensive formatting utilities:
- Date/time formatting (ISO to readable)
- Duration calculation and formatting
- Number formatting (decimals, K/M/B suffixes)
- Percentage and currency formatting
- Status colorization with thresholds
- Parameter dictionary formatting
- Trend calculation

### 🎨 Styling System

Professional dark theme with:
- Color-coded status indicators (🟢🟡🔴⚪)
- High-contrast design for readability
- Hover effects and animations
- Responsive grid layouts
- Consistent spacing and padding
- Button variants (primary, success, warning, error)

### ⌨️ Keyboard Shortcuts

- `q` - Quit application
- `d` - Switch to Dashboard tab
- `r` - Switch to Runs tab
- `l` - Switch to Leaderboard tab
- `o` - Switch to Optimization tab
- `F5` - Refresh current view
- `Tab` - Navigate between widgets
- `↑↓` - Navigate table rows
- `Enter` - Select table row

### 🖱️ Mouse Support

Full mouse interaction:
- Click tabs to switch views
- Click buttons to trigger actions
- Click table rows to view details
- Scroll with mouse wheel
- Hover for visual feedback

### 📦 New Dependencies

Added to `pyproject.toml`:
- `textual>=0.47.0` - Modern TUI framework
- `plotext>=5.2.8` - Terminal plotting (for future features)

### 🚀 CLI Integration

New command added:
```bash
quantbot dashboard [--db-path PATH]
```

Accessible alongside existing commands:
- `quantbot run` - Run backtests
- `quantbot optimize` - Run optimization
- `quantbot report` - Generate reports
- `quantbot dashboard` - Launch TUI ⭐ NEW

### 📚 Documentation

New documentation files:
- `docs/TUI_QUICK_START.md` - Complete user guide
- `docs/TUI_IMPLEMENTATION_SUMMARY.md` - Technical documentation
- `cli/tui/README.md` - Architecture and features
- `examples/tui_demo.py` - Demo data generator

### 🏗️ Architecture

**New Directory Structure:**
```
cli/tui/
├── __init__.py
├── app.py              # Main TUI application
├── styles.tcss         # CSS styling (400+ lines)
├── widgets.py          # Custom widgets
├── utils.py            # Formatting utilities
├── README.md           # Architecture docs
└── screens/
    ├── __init__.py
    ├── dashboard.py    # Dashboard screen
    ├── runs.py         # Runs list screen
    ├── leaderboard.py  # Leaderboard screen
    └── optimization.py # Optimization monitor
```

**Data Integration:**
- Connects to existing DAL repositories
- Uses `RunsRepository` for backtest runs
- Uses `TrialsRepository` for optimization data
- Uses `ResultsRepository` for result artifacts
- No database schema changes required

### 🔧 Technical Details

**Performance:**
- Efficient indexed database queries
- Lazy loading (data loaded only when needed)
- Smart refresh (only active view updates)
- Configurable auto-refresh interval
- Proper connection lifecycle management

**Code Quality:**
- ~3,500+ lines of new code
- Comprehensive docstrings
- Type hints throughout
- No linting errors
- Modular architecture
- Reusable components

### ✅ Backwards Compatibility

- TUI is completely optional
- All existing CLI commands unchanged
- No database schema changes
- No breaking changes
- Can be disabled by not using `dashboard` command

### 🎯 Use Cases

1. **Real-time Monitoring**: Watch optimization runs progress live
2. **Quick Analysis**: Browse recent runs and their performance
3. **Parameter Discovery**: Find best-performing parameters in leaderboard
4. **System Health**: Check system status at a glance
5. **Debugging**: View detailed run information and error messages

### 📊 Example Workflow

```bash
# Terminal 1: Run optimization
quantbot optimize --from 2024-01-01 --to 2024-12-31 \
  --policy FixedStop --n-trials 1000 --seed 42

# Terminal 2: Monitor in real-time
quantbot dashboard
# Press 'o' for Optimization Monitor
# Watch live progress and metrics
```

### 🚀 Future Enhancements

Planned features:
- Real-time charts using plotext
- Export functionality (CSV, JSON)
- Side-by-side run comparison
- Advanced filtering and search
- Alert notifications
- Custom dashboard layouts
- Log viewer integration
- Remote monitoring support

### 🐛 Bug Fixes

N/A - This is a new feature with no prior bugs to fix.

### 📝 Notes

- The TUI requires a terminal with 256-color support
- Minimum recommended terminal size: 120x30 characters
- Auto-refresh can be toggled off for slower systems
- All data is read-only (no modifications through TUI)

### 👥 Credits

Developed as part of the QuantBot Lab project to enhance user experience and provide real-time visibility into backtesting and optimization operations.

### 📖 Getting Started

1. **Install dependencies:**
   ```bash
   pip install -e .
   ```

2. **Generate demo data** (optional):
   ```bash
   python examples/tui_demo.py
   ```

3. **Launch the dashboard:**
   ```bash
   quantbot dashboard
   ```

4. **Explore the interface:**
   - Press `d`, `r`, `l`, `o` to switch tabs
   - Click on rows to view details
   - Press `F5` to refresh
   - Press `q` to quit

5. **Read the documentation:**
   - [Quick Start Guide](docs/TUI_QUICK_START.md)
   - [Implementation Summary](docs/TUI_IMPLEMENTATION_SUMMARY.md)
   - [TUI README](cli/tui/README.md)

### 🎉 Summary

The TUI feature represents a significant enhancement to QuantBot Lab, providing users with a powerful, intuitive interface for monitoring and analyzing backtesting operations. With over 3,500 lines of well-documented code, comprehensive styling, and seamless integration with existing infrastructure, the TUI is production-ready and immediately usable.

---

**Version**: 1.1.0  
**Release Date**: January 21, 2026  
**Status**: ✅ Production Ready

