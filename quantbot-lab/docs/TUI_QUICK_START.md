# QuantBot Lab TUI - Quick Start Guide

## Installation

First, ensure you have the TUI dependencies installed:

```bash
cd quantbot-lab
pip install -e .
```

The TUI dependencies (`textual` and `plotext`) are included in the main `pyproject.toml`.

## Launching the Dashboard

### Basic Usage

```bash
# Launch with default database path (./data/alerts.duckdb)
quantbot dashboard

# Or using the Python module directly
python -m cli.main dashboard
```

### Custom Database Path

```bash
# Use a different database
quantbot dashboard --db-path ./data/optimization.duckdb

# Use an absolute path
quantbot dashboard --db-path /path/to/your/database.duckdb
```

## Interface Overview

The TUI has 4 main tabs accessible via keyboard shortcuts:

### 1. Dashboard (Press `d`)

**System Overview Section:**
- Total Runs counter
- Running jobs counter
- Completed jobs counter
- Failed jobs counter

**Recent Runs Table:**
- Last 10 backtest runs
- Status indicators with colors
- Duration and timing information
- Quick metrics preview

**Recent Optimizations Table:**
- Last 10 optimization runs
- Current phase tracking
- Trial and champion counts
- Status updates

### 2. Runs List (Press `r`)

**Features:**
- Comprehensive list of all backtest runs
- Filter by status (All, Running, Complete, Failed)
- Click on any run to see detailed information
- Detailed metrics including:
  - Run specification
  - Time range and universe
  - Performance metrics
  - Result artifacts

**Usage:**
1. Use filter buttons to narrow down runs
2. Click on a row to view details
3. Details appear in the right panel
4. Press Refresh to update the list

### 3. Leaderboard (Press `l`)

**Top Champions Section:**
- Ranking of best optimization champions
- Island information
- Discovery scores
- Gate validation status

**Top Trials Section:**
- Ranking of all optimization trials
- Performance metrics
- Parameter values
- Gate pass/fail indicators

**Sorting Options:**
- Robust Score (default)
- Test Return
- Sharpe Ratio
- Win Rate

**Toggle Passing Only:**
- Filter to show only trials that passed gates

**Usage:**
1. Use sort buttons to change ranking criteria
2. Toggle "Passing Only" to filter results
3. Click on any champion/trial to see full details
4. Details include stress lane results and parameters

### 4. Optimization Monitor (Press `o`)

**Active Runs Panel:**
- List of currently running optimizations
- Phase progress indicators
- Status updates

**Phase Progress Section:**
Shows progress for all 5 phases:
1. **Discovery**: Random search with walk-forward validation
2. **Clustering**: Parameter island formation
3. **Champion Selection**: Best candidate from each island
4. **Stress Validation**: Testing across stress lanes
5. **Final Selection**: Maximin winner identification

**Live Metrics:**
- Total trials completed
- Passing rate percentage
- Number of islands formed
- Number of champions selected
- Best score achieved
- Average score

**Recent Trials Stream:**
- Real-time feed of latest trial results
- Score and gate status
- Timestamp

**Auto-Refresh:**
- Enabled by default (5-second interval)
- Toggle with "Auto Refresh" button
- Manual refresh with "Refresh Now" button

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `q` | Quit the application |
| `d` | Switch to Dashboard tab |
| `r` | Switch to Runs tab |
| `l` | Switch to Leaderboard tab |
| `o` | Switch to Optimization tab |
| `F5` | Refresh current view |
| `Tab` | Move between widgets |
| `↑↓` | Navigate table rows |
| `Enter` | Select table row |

## Mouse Support

The TUI fully supports mouse interaction:
- Click on tabs to switch views
- Click on buttons to trigger actions
- Click on table rows to view details
- Scroll with mouse wheel
- Hover for visual feedback

## Tips & Tricks

### Monitoring Active Optimizations

1. Launch the dashboard: `quantbot dashboard`
2. Press `o` to go to Optimization Monitor
3. The view will auto-refresh every 5 seconds
4. Watch phase progress bars update in real-time
5. Monitor live metrics for trial success rate

### Finding Best Parameters

1. Press `l` to go to Leaderboard
2. Click "Robust Score" to sort by overall performance
3. Toggle "Passing Only" to see only validated parameters
4. Click on top champions to see their parameter values
5. Check stress lane results to verify robustness

### Reviewing Past Runs

1. Press `r` to go to Runs List
2. Use filter buttons to narrow by status
3. Click on any run to see full details
4. Review metrics and artifacts
5. Compare run specifications

### Quick System Health Check

1. Press `d` for Dashboard
2. Check the 4 metric cards at the top
3. Scan recent runs table for failures
4. Review recent optimizations status

## Troubleshooting

### TUI Won't Launch

**Error: "TUI dependencies not installed"**
```bash
pip install textual plotext
```

**Error: "Database not found"**
```bash
# Specify the correct path
quantbot dashboard --db-path ./data/alerts.duckdb

# Or check if the database exists
ls -la data/
```

### No Data Showing

1. Ensure you've run some backtests first:
   ```bash
   quantbot run --from 2024-01-01 --to 2024-01-31 --token SOL
   ```

2. Check database path is correct

3. Press `F5` to refresh the view

### Slow Performance

1. Disable auto-refresh in Optimization Monitor
2. Use filters to reduce data volume
3. Check database size and optimize if needed

### Display Issues

**Terminal too small:**
- Resize terminal to at least 120x30 characters
- Some widgets adapt to smaller sizes

**Colors not showing:**
- Ensure your terminal supports 256 colors
- Try a different terminal emulator

**Garbled text:**
- Update textual: `pip install --upgrade textual`
- Check terminal encoding is UTF-8

## Integration with Workflow

### Typical Workflow

1. **Start an optimization:**
   ```bash
   quantbot optimize --from 2024-01-01 --to 2024-01-31 \
     --policy FixedStop --n-trials 200 --seed 42
   ```

2. **Monitor in TUI:**
   ```bash
   # In another terminal
   quantbot dashboard
   # Press 'o' for Optimization Monitor
   ```

3. **Review results:**
   - Check Leaderboard for best parameters
   - Review Runs List for detailed metrics
   - Export data if needed

4. **Run backtest with winning parameters:**
   ```bash
   quantbot run --from 2024-01-01 --to 2024-01-31 \
     --token SOL --seed 42
   ```

### Continuous Monitoring

For long-running optimizations, keep the TUI open:

```bash
# Terminal 1: Run optimization
quantbot optimize --from 2024-01-01 --to 2024-12-31 \
  --policy FixedStop --n-trials 1000

# Terminal 2: Monitor progress
quantbot dashboard
# Press 'o' and enable auto-refresh
```

## Advanced Usage

### Custom Refresh Interval

Currently set to 5 seconds. To modify, edit:
```python
# cli/tui/screens/optimization.py
self.refresh_timer = self.set_interval(5.0, self.refresh_data)
# Change 5.0 to your desired interval in seconds
```

### Exporting Data

While viewing details in any screen, you can:
1. Copy text from the details panel
2. Use terminal's built-in copy functionality
3. Screenshot with terminal tools

### Multiple Databases

Monitor different databases by launching multiple instances:

```bash
# Terminal 1: Production database
quantbot dashboard --db-path ./data/production.duckdb

# Terminal 2: Development database
quantbot dashboard --db-path ./data/dev.duckdb
```

## Next Steps

- Explore the [TUI README](../quantbot-lab/cli/tui/README.md) for architecture details
- Check out [QUICKSTART.md](../quantbot-lab/QUICKSTART.md) for running backtests
- Review [optimization workflow docs](../quantbot-lab/docs/optimization.md)

## Support

For issues or questions:
1. Check the main project README
2. Review documentation in `docs/`
3. Check terminal compatibility
4. Verify database schema is up to date

