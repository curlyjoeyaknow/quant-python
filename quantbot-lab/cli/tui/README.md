# QuantBot Lab TUI (Text User Interface)

An interactive terminal-based dashboard for monitoring and managing QuantBot backtesting operations.

## Features

### 📊 Dashboard
- **System Overview**: Real-time metrics showing total runs, active runs, completed, and failed
- **Recent Runs**: Table showing the latest backtest runs with status and performance
- **Recent Optimizations**: Overview of optimization runs with phase tracking

### 🏃 Runs List
- **Comprehensive Run List**: View all backtest runs with filtering by status
- **Detailed Run Information**: Click on any run to see full details including:
  - Run specification (time range, universe, parameters)
  - Performance metrics (returns, Sharpe ratio, drawdown)
  - Result artifacts (candles, signals, trades)
- **Filters**: Filter by status (All, Running, Complete, Failed)

### 🏆 Leaderboard
- **Top Champions**: Ranking of best-performing optimization champions
- **Top Trials**: Ranking of all optimization trials
- **Sorting Options**: Sort by robust score, test return, Sharpe ratio, or win rate
- **Gate Status**: Visual indicators for parameter gate validation
- **Detailed Metrics**: Click on any champion or trial for full details including:
  - Performance metrics
  - Parameter values
  - Stress lane validation results
  - Island information

### 🎯 Optimization Monitor
- **Live Progress Tracking**: Real-time monitoring of active optimization runs
- **Phase Progress**: Visual progress bars for all 5 optimization phases:
  1. Discovery (Random search + walk-forward validation)
  2. Clustering (Parameter island formation)
  3. Champion Selection (Best from each island)
  4. Stress Validation (Testing across stress lanes)
  5. Final Selection (Maximin winner)
- **Live Metrics**: Real-time updates of:
  - Total trials completed
  - Passing rate
  - Number of islands
  - Number of champions
  - Best and average scores
- **Recent Trials**: Stream of most recent trial results
- **Auto-Refresh**: Configurable auto-refresh (default: 5 seconds)

## Usage

### Launch the Dashboard

```bash
# Default database path
quantbot dashboard

# Custom database path
quantbot dashboard --db-path ./data/optimization.duckdb
```

### Keyboard Shortcuts

- `q` - Quit the application
- `d` - Switch to Dashboard tab
- `r` - Switch to Runs tab
- `l` - Switch to Leaderboard tab
- `o` - Switch to Optimization tab
- `F5` - Refresh current view

### Navigation

- Use `Tab` to move between widgets
- Use arrow keys to navigate tables
- Click on table rows to view details
- Use mouse or keyboard to interact with buttons

## Architecture

### Components

```
cli/tui/
├── __init__.py
├── app.py                 # Main TUI application
├── styles.tcss            # CSS styling
├── widgets.py             # Custom widgets
├── screens/
│   ├── __init__.py
│   ├── dashboard.py       # Dashboard screen
│   ├── runs.py            # Runs list screen
│   ├── leaderboard.py     # Leaderboard screen
│   └── optimization.py    # Optimization monitor screen
└── README.md
```

### Data Flow

1. **Repositories**: TUI screens connect to DAL repositories (RunsRepository, TrialsRepository, ResultsRepository)
2. **Real-time Updates**: Optimization monitor uses timers for auto-refresh
3. **Event Handling**: User interactions trigger data refreshes and view updates

### Custom Widgets

- `MetricCard`: Display key metrics with labels and values
- `PhaseProgress`: Show progress for optimization phases
- `SparklineWidget`: ASCII sparkline charts
- `MetricDisplay`: Metric with trend indicators
- `StatusIndicator`: Color-coded status display
- `TimerWidget`: Elapsed time display
- `ProgressCard`: Progress with multiple metrics
- `InfoPanel`: Key-value information display

## Styling

The TUI uses Textual's CSS-like styling system (TCSS). Styles are defined in `styles.tcss` and include:

- Color-coded status indicators (green/yellow/red)
- Responsive grid layouts
- Hover effects for interactive elements
- Progress bar animations
- Themed components matching QuantBot branding

## Performance

- **Efficient Queries**: Uses indexed database queries for fast data retrieval
- **Lazy Loading**: Data loaded only when screens are active
- **Configurable Refresh**: Auto-refresh can be toggled on/off
- **Pagination**: Large result sets are paginated for performance

## Dependencies

- `textual>=0.47.0` - Modern TUI framework
- `plotext>=5.2.8` - Terminal plotting (for future chart features)
- `rich>=13.0.0` - Rich text formatting (already in dependencies)

## Future Enhancements

- [ ] Real-time charts using plotext
- [ ] Export functionality (CSV, JSON)
- [ ] Run comparison side-by-side
- [ ] Parameter space visualization
- [ ] Alert notifications for completed runs
- [ ] Search and filter capabilities
- [ ] Custom dashboard layouts
- [ ] Performance profiling view
- [ ] Log viewer integration

