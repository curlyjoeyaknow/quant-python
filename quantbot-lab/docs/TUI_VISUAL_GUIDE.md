# QuantBot Lab TUI - Visual Guide

## Interface Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    QuantBot Backtesting Lab                             │
│              Interactive Dashboard & Monitoring                         │
├─────────────────────────────────────────────────────────────────────────┤
│ [Dashboard] [Recent Runs] [Leaderboard] [Optimization]                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│                        ACTIVE TAB CONTENT                               │
│                                                                         │
│                                                                         │
├─────────────────────────────────────────────────────────────────────────┤
│ q:Quit d:Dashboard r:Runs l:Leaderboard o:Optimization F5:Refresh     │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tab 1: Dashboard (Press 'd')

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 📊 System Overview                                                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │  Total   │  │ Running  │  │Completed │  │  Failed  │              │
│  │  Runs    │  │          │  │          │  │          │              │
│  │   125    │  │    3     │  │   118    │  │    4     │              │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘              │
│                                                                         │
├─────────────────────────────────────────────────────────────────────────┤
│ 🏃 Recent Runs                                                          │
├─────────────────────────────────────────────────────────────────────────┤
│ Run ID    │ Status    │ Started     │ Duration │ Metrics               │
│───────────┼───────────┼─────────────┼──────────┼───────────────────────│
│ abc123... │ 🟢 Complete│ 01-20 14:32│ 125.3s   │ Return: 15.2%        │
│ def456... │ 🟡 Running│ 01-21 09:15│ N/A      │ N/A                  │
│ ghi789... │ 🟢 Complete│ 01-19 22:10│ 98.7s    │ Return: -3.5%        │
│                                                                         │
├─────────────────────────────────────────────────────────────────────────┤
│ 🎯 Recent Optimizations                                                 │
├─────────────────────────────────────────────────────────────────────────┤
│ Run ID    │ Phase      │ Trials │ Champions │ Status                   │
│───────────┼────────────┼────────┼───────────┼──────────────────────────│
│ opt123... │ discovery  │ 200    │ 0         │ 🟡 Running              │
│ opt456... │ complete   │ 200    │ 3         │ 🟢 Complete             │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tab 2: Runs List (Press 'r')

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 🏃 Backtest Runs                                                        │
├─────────────────────────────────────────────────────────────────────────┤
│ [All] [Running] [Complete] [Failed]                      [Refresh]     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│ ┌─────────────────────────────────┬─────────────────────────────────┐ │
│ │ Run ID    │ Status │ Started    │ │ Run Details                   │ │
│ │───────────┼────────┼────────────│ │                               │ │
│ │ abc123... │ ✓      │ 01-20 14:32│ │ Run ID: abc123def456...       │ │
│ │ def456... │ ⟳      │ 01-21 09:15│►│ Status: Complete              │ │
│ │ ghi789... │ ✓      │ 01-19 22:10│ │ Spec Hash: hash_abc123        │ │
│ │           │        │            │ │                               │ │
│ │           │        │            │ │ Run Specification             │ │
│ │           │        │            │ │ Tokens: SOL                   │ │
│ │           │        │            │ │ Time Range: 2024-01-01 to ... │ │
│ │           │        │            │ │ Interval: 5m                  │ │
│ │           │        │            │ │                               │ │
│ │           │        │            │ │ Metrics Summary               │ │
│ │           │        │            │ │ Initial Capital: $10,000.00   │ │
│ │           │        │            │ │ Final Capital: $11,520.00     │ │
│ │           │        │            │ │ Total Return: 15.2%           │ │
│ │           │        │            │ │ Sharpe Ratio: 1.85            │ │
│ └─────────────────────────────────┴─────────────────────────────────┘ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tab 3: Leaderboard (Press 'l')

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 🏆 Optimization Leaderboard                                             │
├─────────────────────────────────────────────────────────────────────────┤
│ Sort: [Robust Score] [Test R] [Sharpe] [Win Rate]  [Passing Only]     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│ 🥇 Top Champions                                                        │
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │Rank│Champion ID│Island │Score │Test R│Gates│Parameters           │ │
│ │────┼───────────┼───────┼──────┼──────┼─────┼─────────────────────│ │
│ │ 🥇 │ champ123..│ isl_1 │0.1845│0.1723│ ✓   │sl=0.05, tp=0.15...  │ │
│ │ 🥈 │ champ456..│ isl_2 │0.1782│0.1654│ ✓   │sl=0.03, tp=0.12...  │ │
│ │ 🥉 │ champ789..│ isl_3 │0.1698│0.1589│ ✓   │sl=0.07, tp=0.18...  │ │
│ │ 4  │ champ012..│ isl_1 │0.1567│0.1432│ ✓   │sl=0.04, tp=0.14...  │ │
│ └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
│ 📊 Top Trials                                                           │
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │Rank│Trial ID   │Robust │Test R│Train R│Ratio│Gates│Parameters    │ │
│ │────┼───────────┼───────┼──────┼───────┼─────┼─────┼──────────────│ │
│ │ 1  │ trial123..│0.1923 │0.1856│0.1990 │0.933│ ✓   │sl=0.05...    │ │
│ │ 2  │ trial456..│0.1845 │0.1789│0.1901 │0.941│ ✓   │sl=0.04...    │ │
│ │ 3  │ trial789..│0.1798 │0.1723│0.1873 │0.920│ ✓   │sl=0.06...    │ │
│ └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tab 4: Optimization Monitor (Press 'o')

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 🎯 Optimization Monitor                                                 │
├─────────────────────────────────────────────────────────────────────────┤
│ [Select Run] [Auto Refresh: ON] [Refresh Now]  Last: 14:32:15         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│ ┌─────────────────────┬───────────────────────────────────────────────┐│
│ │ Active Runs         │ Run Details: opt_abc123                       ││
│ │─────────────────────│                                               ││
│ │Run ID │Phase │Status│ Run ID: opt_abc123def456...                   ││
│ │───────┼──────┼──────│ Mode: island-gates                            ││
│ │opt123.│disc. │ ⟳    │ Status: Running                               ││
│ │opt456.│compl.│ ✓    │ Current Phase: discovery                      ││
│ │       │      │      │ Trials Target: 200                            ││
│ │       │      │      │ Clusters: 3                                   ││
│ └─────────────────────┴───────────────────────────────────────────────┘│
│                                                                         │
│ 📈 Phase Progress                                                       │
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │ 1. Discovery                                                       │ │
│ │ ████████████████████░░░░░░░░░░░░░░░░░░░░  50%                     │ │
│ │ 🟡 Running - 100/200 trials complete                               │ │
│ │                                                                    │ │
│ │ 2. Clustering                                                      │ │
│ │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  0%                      │ │
│ │ ⚪ Pending...                                                       │ │
│ │                                                                    │ │
│ │ 3. Champion Selection                                              │ │
│ │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  0%                      │ │
│ │ ⚪ Pending...                                                       │ │
│ └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
│ 📊 Live Metrics                                                         │
│ ┌──────────┬──────────┬──────────┬──────────┬──────────┬──────────┐  │
│ │ Trials   │ Passing  │ Islands  │Champions │Best Score│Avg Score │  │
│ │   100    │ 32 (32%) │    0     │    0     │  0.1845  │  0.0923  │  │
│ └──────────┴──────────┴──────────┴──────────┴──────────┴──────────┘  │
│                                                                         │
│ 🔬 Recent Trials                                                        │
│ ┌───────────────────────────────────────────────────────────────────┐ │
│ │Trial ID   │ Score  │ Test R │ Gates │ Time    │                   │ │
│ │───────────┼────────┼────────┼───────┼─────────┤                   │ │
│ │trial100...│ 0.1234 │ 0.1156 │   ✓   │ 14:32:15│                   │ │
│ │trial099...│ 0.0987 │ 0.0923 │   ✗   │ 14:32:10│                   │ │
│ │trial098...│ 0.1456 │ 0.1389 │   ✓   │ 14:32:05│                   │ │
│ └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Color Coding Legend

### Status Indicators
- 🟢 **Green** - Complete/Success
- 🟡 **Yellow** - Running/In Progress
- 🔴 **Red** - Failed/Error
- ⚪ **White** - Pending/Unknown

### Gate Status
- ✓ **Green Check** - Passed gates
- ✗ **Red X** - Failed gates

### Medals (Leaderboard)
- 🥇 **Gold** - Rank 1
- 🥈 **Silver** - Rank 2
- 🥉 **Bronze** - Rank 3

### Progress Bars
- █ **Solid** - Completed progress
- ░ **Light** - Remaining progress

## Navigation Flow

```
┌─────────────┐
│   Launch    │
│  Dashboard  │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────┐
│         Main Interface                  │
│  ┌────────────────────────────────┐    │
│  │  Tab Selection (d/r/l/o)       │    │
│  └────────────────────────────────┘    │
│         │                               │
│         ▼                               │
│  ┌──────────────┬──────────────┐       │
│  │  Dashboard   │  Runs List   │       │
│  │     (d)      │     (r)      │       │
│  └──────────────┴──────────────┘       │
│  ┌──────────────┬──────────────┐       │
│  │ Leaderboard  │ Optimization │       │
│  │     (l)      │     (o)      │       │
│  └──────────────┴──────────────┘       │
│                                         │
│  Each tab has:                          │
│  - Tables (click rows)                  │
│  - Filters/Controls                     │
│  - Details panels                       │
│  - Refresh (F5)                         │
└─────────────────────────────────────────┘
       │
       ▼
┌─────────────┐
│    Quit     │
│     (q)     │
└─────────────┘
```

## Interaction Patterns

### 1. Viewing Run Details
```
Runs Tab → Click Row → Details Panel Updates
```

### 2. Sorting Leaderboard
```
Leaderboard Tab → Click Sort Button → Table Reorders
```

### 3. Monitoring Optimization
```
Optimization Tab → Select Run → Auto-refresh Updates Every 5s
```

### 4. Filtering Runs
```
Runs Tab → Click Filter Button → Table Filters → Click Row → Details
```

## Typical Workflows

### Workflow 1: Check System Health
```
1. Launch: quantbot dashboard
2. Press 'd' for Dashboard
3. Review metric cards (total, running, completed, failed)
4. Scan recent runs table for issues
5. Check recent optimizations status
```

### Workflow 2: Find Best Parameters
```
1. Launch: quantbot dashboard
2. Press 'l' for Leaderboard
3. Click "Robust Score" to sort
4. Toggle "Passing Only" to filter
5. Click top champion to see parameters
6. Review stress lane results
7. Copy parameters for use in backtest
```

### Workflow 3: Monitor Active Optimization
```
1. Terminal 1: quantbot optimize --from ... --to ...
2. Terminal 2: quantbot dashboard
3. Press 'o' for Optimization Monitor
4. Select the active run from list
5. Watch phase progress bars
6. Monitor live metrics
7. Check recent trials stream
8. Wait for completion
```

### Workflow 4: Review Past Run
```
1. Launch: quantbot dashboard
2. Press 'r' for Runs List
3. Use filters to find run (e.g., "Complete")
4. Click on the run row
5. Review details panel:
   - Run specification
   - Time range
   - Performance metrics
   - Result artifacts
6. Note run_id for further analysis
```

## Screen Size Recommendations

### Minimum
- **Width**: 80 columns
- **Height**: 24 rows
- **Note**: Some features may be cramped

### Recommended
- **Width**: 120 columns
- **Height**: 30 rows
- **Note**: Optimal viewing experience

### Ideal
- **Width**: 140+ columns
- **Height**: 40+ rows
- **Note**: Full details visible without scrolling

## Terminal Compatibility

### Fully Supported
- ✅ iTerm2 (macOS)
- ✅ Terminal.app (macOS)
- ✅ GNOME Terminal (Linux)
- ✅ Konsole (Linux)
- ✅ Windows Terminal (Windows)
- ✅ Alacritty (Cross-platform)
- ✅ Kitty (Cross-platform)

### Partially Supported
- ⚠️ PuTTY (Limited colors)
- ⚠️ CMD.exe (Limited features)

### Not Supported
- ❌ Very old terminals without 256-color support
- ❌ Terminals without UTF-8 encoding

## Tips for Best Experience

1. **Use a modern terminal** with 256-color support
2. **Maximize terminal window** for best layout
3. **Enable mouse support** in your terminal
4. **Use monospace font** for proper alignment
5. **Adjust font size** for comfortable reading
6. **Enable auto-refresh** for live monitoring
7. **Use keyboard shortcuts** for quick navigation
8. **Keep terminal focused** to receive keyboard input

## Troubleshooting Visual Issues

### Tables Not Aligned
- Ensure monospace font is used
- Increase terminal width
- Check UTF-8 encoding

### Colors Not Showing
- Verify 256-color support: `echo $TERM`
- Should show: `xterm-256color` or similar
- Update terminal settings if needed

### Text Overlapping
- Increase terminal size
- Reduce font size
- Use full-screen mode

### Progress Bars Not Rendering
- Check UTF-8 support
- Update textual: `pip install --upgrade textual`
- Try different terminal emulator

## Summary

The TUI provides a powerful, intuitive interface for monitoring QuantBot Lab operations. With clear visual hierarchy, color-coded status indicators, and real-time updates, it enhances the user experience significantly while maintaining the command-line workflow that developers prefer.

