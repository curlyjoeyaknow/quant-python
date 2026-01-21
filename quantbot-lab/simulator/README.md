# Simulator Layer

The Simulator Layer is the core backtesting engine that executes deterministic candle replay and position management.

## Overview

The simulator provides:
- **Deterministic candle-by-candle replay** (game engine style)
- **Position state machine** for tracking positions, stops, and P&L
- **Execution policy plugins** for flexible position management
- **Fill model plugins** for order execution simulation
- **Event ledger** for complete audit trail

## Architecture

```
simulator/
├── replay.py              # Candle replay loop (main engine)
├── state.py               # Position state machine
├── events.py              # Event ledger system
├── execution/
│   ├── base.py            # ExecutionPolicyPlugin interface
│   ├── executor.py        # Policy executor
│   └── plugins/           # 5 execution policy plugins
│       ├── trailing_stop.py
│       ├── position_sizing.py
│       ├── break_even_rule.py
│       ├── ladder_exits.py
│       └── reentry_rule.py
└── fills/
    ├── base.py            # FillModelPlugin interface
    └── plugins/
        └── close_price_fill.py  # Default fill model
```

## Quick Start

### Basic Usage

```python
from simulator.replay import CandleReplaySimulator
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.execution.plugins import TrailingStop, PositionSizing
from simulator.fills.plugins import ClosePriceFill
from signals.executor import SignalPipelineExecutor
from signals.plugins import CrossAboveVWAP

# Setup signal executor
signal_plugins = [CrossAboveVWAP(name="vwap_cross", version="1.0.0")]
signal_executor = SignalPipelineExecutor(signal_plugins)

# Setup execution policies
execution_plugins = [
    PositionSizing(params={"risk_per_trade_pct": 0.02}),
    TrailingStop(params={"distance": 0.02, "activation_profit_pct": 0.01}),
]
execution_executor = ExecutionPolicyExecutor(execution_plugins)

# Setup fill model
fill_model = ClosePriceFill()

# Create simulator
simulator = CandleReplaySimulator(
    candles_df=candles,
    features_df=features,
    signal_executor=signal_executor,
    execution_executor=execution_executor,
    fill_model=fill_model,
    initial_capital=10000.0,
    seed=42,  # For deterministic results
)

# Run simulation
results = simulator.run()

# Save events
simulator.save_events(Path("output/events.parquet"))

# Print results
print(f"Final Capital: ${results['final_capital']:.2f}")
print(f"Total Return: {results['total_return_pct']:.2%}")
print(f"Trades: {results['trade_count']}")
print(f"Win Rate: {results['win_rate']:.2%}")
```

## Components

### 1. Position State Machine (`state.py`)

Tracks position state, stops, and P&L:

```python
from simulator.state import PositionState, PositionStateType

state = PositionState(initial_capital=10000.0)

# Enter position
state.enter_position(
    size=100.0,
    entry_price=50.0,
    entry_timestamp=timestamp,
)

# Set stops
state.set_stop_loss(45.0)
state.set_take_profit(60.0)

# Enable trailing stop
state.enable_trailing_stop(distance=2.0)

# Update trailing stop
state.update_trailing_stop(current_price=55.0)

# Check if stop hit
stop_type = state.check_stop_hit(current_price=53.0)

# Exit position
trade_record = state.exit_position(
    exit_price=55.0,
    exit_timestamp=timestamp,
    reason="take_profit",
)
```

**States**: `NO_POSITION`, `LONG`, `SHORT`, `PENDING_ENTRY`, `PENDING_EXIT`

### 2. Event Ledger (`events.py`)

Records all simulation events:

```python
from simulator.events import EventLedger

ledger = EventLedger()

# Record events
ledger.record_fill(timestamp, side="BUY", quantity=100.0, price=50.0)
ledger.record_position_enter(timestamp, side="LONG", size=100.0, entry_price=50.0)
ledger.record_stop_change(timestamp, stop_price=45.0, reason="trailing_stop")
ledger.record_position_exit(timestamp, exit_price=55.0, pnl=500.0, reason="take_profit")

# Save to Parquet
fingerprint = ledger.save(Path("events.parquet"))

# Load from Parquet
loaded_ledger = EventLedger.load(Path("events.parquet"))

# Query events
fill_events = ledger.get_events_by_type(EventType.FILL)
```

**Event Types**: `FILL`, `PARTIAL_EXIT`, `STOP_CHANGE`, `STOP_HIT`, `POSITION_ENTER`, `POSITION_EXIT`, `POSITION_UPDATE`, `SIGNAL_FIRED`, `REENTRY_ARMED`, `REENTRY_EXECUTE`

### 3. Execution Policy Plugins

#### TrailingStop

Manages trailing stop loss that moves with favorable price action:

```python
from simulator.execution.plugins import TrailingStop

plugin = TrailingStop(
    params={
        "distance": 0.02,              # 2% distance
        "distance_type": "percentage",  # or "absolute"
        "activation_profit_pct": 0.01,  # Activate after 1% profit
    }
)
```

#### PositionSizing

Calculates position size based on risk:

```python
from simulator.execution.plugins import PositionSizing

plugin = PositionSizing(
    params={
        "risk_per_trade_pct": 0.02,    # Risk 2% per trade
        "max_position_pct": 0.25,       # Max 25% of capital
        "sizing_method": "risk_based",  # or "fixed_percentage"
    }
)
```

#### BreakEvenRule

Moves stop to break-even after profit threshold:

```python
from simulator.execution.plugins import BreakEvenRule

plugin = BreakEvenRule(
    params={
        "activation_profit_pct": 0.015,  # Activate after 1.5% profit
        "buffer_pct": 0.001,              # 0.1% buffer above entry
    }
)
```

#### LadderExits

Scales out of position at profit levels:

```python
from simulator.execution.plugins import LadderExits

plugin = LadderExits(
    params={
        "levels": [0.02, 0.05, 0.10],        # 2%, 5%, 10% profit
        "exit_percentages": [0.33, 0.33, 0.34],  # Exit 1/3 at each level
        "move_stop_to_entry": True,           # Move stop after first exit
    }
)
```

#### ReEntryRule

Manages re-entry conditions:

```python
from simulator.execution.plugins import ReEntryRule

plugin = ReEntryRule(
    params={
        "max_reentries": 2,         # Max 2 re-entries
        "cooldown_candles": 3,      # Wait 3 candles before re-entry
        "require_signal": True,     # Require REENTER_ARM signal
    }
)
```

### 4. Fill Model Plugins

#### ClosePriceFill (Default)

Executes market orders at candle close price:

```python
from simulator.fills.plugins import ClosePriceFill

fill_model = ClosePriceFill()

# Fill order
order_intent = OrderIntent(
    side="BUY",
    quantity=100.0,
    timestamp=timestamp,
    order_type="MARKET",
)

fill_event = fill_model.fill(order_intent, candle)
```

**Features**:
- No slippage
- No partial fills
- Deterministic execution
- Market orders only (v1)

### 5. Candle Replay Simulator (`replay.py`)

Main simulation engine:

**Game Engine Loop**:
1. Gather candle (OHLCV)
2. Fetch features (Time Fence API)
3. Generate signals (SignalPipelineExecutor)
4. Execute policies (ExecutionPolicyExecutor)
5. Process fills (FillModelPlugin)
6. Update state (PositionState)
7. Record events (EventLedger)
8. Check stops

**Features**:
- Deterministic execution (seed-controlled)
- Single-threaded
- Time Fence API integration
- Complete audit trail

## Plugin Development

### Creating a Custom ExecutionPolicyPlugin

```python
from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType

class MyCustomPolicy(ExecutionPolicyPlugin):
    def __init__(self, name, version, priority=50, params=None):
        super().__init__(name, version, priority, params)
        # Extract parameters
        self.my_param = self.params.get("my_param", default_value)
        self._validate_params()
    
    def _validate_params(self):
        # Validate parameters
        if self.my_param <= 0:
            raise ValueError(f"my_param must be positive")
    
    def execute(self, state, candle, signals):
        events = []
        
        # Your policy logic here
        if some_condition:
            events.append(TradeEvent(
                event_type=TradeEventType.STOP_CHANGE,
                timestamp=candle.name,
                price=new_stop_price,
                params={"reason": "my_custom_rule"},
            ))
        
        return events
```

### Creating a Custom FillModelPlugin

```python
from simulator.fills.base import FillModelPlugin, FillEvent

class MyCustomFillModel(FillModelPlugin):
    def __init__(self, name, version, params=None):
        super().__init__(name, version, params)
        self.slippage = self.params.get("slippage", 0.001)
        self._validate_params()
    
    def fill(self, order_intent, candle):
        # Your fill logic here
        fill_price = candle["close"] * (1 + self.slippage)
        
        return FillEvent(
            side=order_intent.side,
            quantity=order_intent.quantity,
            fill_price=fill_price,
            timestamp=order_intent.timestamp,
            order_intent=order_intent,
            params={"fill_model": "MyCustomFillModel", "slippage": self.slippage},
        )
```

## Testing

```bash
# Run all simulator tests
pytest tests/simulator/ -v

# Run specific test file
pytest tests/simulator/test_state.py -v

# Run with coverage
pytest tests/simulator/ --cov=simulator --cov-report=term-missing
```

## Performance

- **Deterministic**: Same inputs → same outputs (seed-controlled)
- **Efficient**: O(n) candle iteration
- **Memory**: Minimal overhead (streaming approach)
- **Storage**: Parquet compression for events

## Best Practices

1. **Always set a seed** for reproducibility
2. **Use priority ordering** for execution policies (lower = higher priority)
3. **Keep plugins pure** (no I/O, no globals, no side effects)
4. **Validate parameters** in plugin constructors
5. **Record all events** for audit trail
6. **Test determinism** (same seed → same results)

## Troubleshooting

### Import Issues

If you encounter import issues, use direct module imports:

```python
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "simulator.state",
    Path("simulator/state.py")
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
```

### Debugging

Enable debug logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

View event ledger:

```python
events_df = simulator.get_events_df()
print(events_df)
```

## Examples

See `tests/simulator/test_replay_integration.py` for comprehensive examples.

## Documentation

- `PHASE_5_COMPLETION_STATUS.md` - Detailed component breakdown
- `PHASE_5_FINAL_SUMMARY.md` - Executive summary
- `PROJECT_STATUS_2026_01_20_UPDATED.md` - Overall project status

## License

See LICENSE file in project root.

