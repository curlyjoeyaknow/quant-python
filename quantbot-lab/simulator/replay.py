"""Deterministic candle replay loop.

This is the core simulation engine that replays candles chronologically
and executes the full pipeline (signals → execution → fills → state updates).
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalType
from signals.executor import SignalPipelineExecutor
from simulator.costs.fees import TradingFees
from simulator.costs.slippage import MarketImpactModel
from simulator.events import EventLedger, EventType
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.fills.base import FillModelPlugin, OrderIntent
from simulator.state import PositionState, PositionStateType
from simulator.time_fence import SimulatorTimeFence

logger = logging.getLogger(__name__)


class CandleReplaySimulator:
    """Deterministic candle replay simulator.

    This is the core backtesting engine that:
    1. Iterates through candles chronologically
    2. Gathers candle data (OHLCV)
    3. Fetches features at current time (precomputed)
    4. Runs signal plugins → generates signals
    5. Runs execution policy plugins → generates trade events
    6. Processes fills via fill model
    7. Updates position state
    8. Records events to event ledger
    9. Checks stops and exits
    
    Features:
    - Deterministic execution (seed-controlled)
    - Single-threaded (no concurrency issues)
    - Time Fence API prevents future data access
    - Complete audit trail via event ledger
    """

    def __init__(
        self,
        candles_df: pd.DataFrame,
        features_df: pd.DataFrame,
         signal_executor: SignalPipelineExecutor,
        execution_executor: ExecutionPolicyExecutor,
        fill_model: FillModelPlugin,
        initial_capital: float = 10000.0,
        seed: Optional[int] = None,
        trading_fees: Optional[TradingFees] = None,
        market_impact_model: Optional[MarketImpactModel] = None,
        apply_costs: bool = True,
    ):
        """Initialize simulator.

        Args:
            candles_df: DataFrame with OHLCV candles (indexed by timestamp)
            features_df: DataFrame with precomputed features (indexed by timestamp)
            signal_executor: Signal executor with signal plugins
            execution_executor: Execution policy executor
            fill_model: Fill model plugin
            initial_capital: Initial capital
            seed: Random seed for determinism
            trading_fees: Trading fees model (default: standard fees)
            market_impact_model: Market impact model for slippage (default: standard model)
            apply_costs: Whether to apply trading costs (fees, slippage) to P&L
        """
        self.candles_df = candles_df.sort_index()
        self.features_df = features_df.sort_index()
        self.signal_executor = signal_executor
        self.execution_executor = execution_executor
        self.fill_model = fill_model
        self.initial_capital = initial_capital
        self.seed = seed
        self.apply_costs = apply_costs
        
        # Initialize cost models
        self.trading_fees = trading_fees or TradingFees()
        self.market_impact_model = market_impact_model or MarketImpactModel()
        
        # Initialize state
        self.state = PositionState(
            initial_capital=initial_capital,
            current_capital=initial_capital,
        )
        
        # Initialize event ledger
        self.ledger = EventLedger()
        
        # Track total costs
        self.total_fees = 0.0
        self.total_slippage_cost = 0.0
        
        # Validate inputs
        self._validate_inputs()
        
        logger.info(
            f"Initialized CandleReplaySimulator: "
            f"candles={len(self.candles_df)}, "
            f"capital={initial_capital}, "
            f"seed={seed}, "
            f"apply_costs={apply_costs}"
        )

    def _validate_inputs(self) -> None:
        """Validate input data."""
        if self.candles_df.empty:
            raise ValueError("candles_df is empty")
        
        if self.features_df.empty:
            raise ValueError("features_df is empty")
        
        # Check that features cover candles
        candle_start = self.candles_df.index[0]
        candle_end = self.candles_df.index[-1]
        feature_start = self.features_df.index[0]
        feature_end = self.features_df.index[-1]
        
        if feature_start > candle_start or feature_end < candle_end:
            logger.warning(
                f"Features may not fully cover candles: "
                f"candles=[{candle_start}, {candle_end}], "
                f"features=[{feature_start}, {feature_end}]"
            )

    def run(self) -> Dict[str, Any]:
        """Run the simulation.

        Returns:
            Dictionary with simulation results
        """
        logger.info("Starting simulation...")
        
        # Iterate through candles chronologically
        for idx, (timestamp, candle) in enumerate(self.candles_df.iterrows()):
            self._process_candle(idx, timestamp, candle)
        
        # Finalize simulation
        results = self._finalize()
        
        logger.info(
            f"Simulation complete: "
            f"{self.state.trade_count} trades, "
            f"final capital: {self.state.current_capital:.2f}"
        )
        
        return results

    def _process_candle(
        self, idx: int, timestamp: pd.Timestamp, candle: pd.Series
    ) -> None:
        """Process a single candle.

        Args:
            idx: Candle index
            timestamp: Candle timestamp
            candle: Candle data (OHLCV)
        """
        logger.debug(f"Processing candle {idx}: {timestamp}")
        
        # 1. Create Time Fence context to ensure no lookahead
        time_fence = SimulatorTimeFence(
            candles_df=self.candles_df,
            features_df=self.features_df,
            current_index=idx,
        )
        
        # Validate no lookahead
        time_fence.validate_no_lookahead("process_candle")
        
        # Get current candle and features up to this point
        current_candles = self.candles_df.iloc[: idx + 1]
        current_features = self.features_df.iloc[: idx + 1] if idx < len(self.features_df) else self.features_df
        
        # 2. Generate signals using signal executor
        # Signal executor processes row-by-row internally, so we pass all data up to current point
        # But we only want signals for the current timestamp, so we'll filter
        all_signals = self.signal_executor.execute(
            candles_df=current_candles,
            features_df=current_features,
        )
        
        # Filter signals to only current timestamp
        signals = [s for s in all_signals if s.timestamp == timestamp]
        
        # Record signals
        for signal in signals:
            # Ensure mint is included in signal_params for deduplication
            signal_params = signal.params.copy() if signal.params else {}
            if "mint" not in signal_params and "mint" in candle.index:
                signal_params["mint"] = candle["mint"]
            
            self.ledger.record_signal(
                timestamp=timestamp,
                signal_type=signal.signal_type.value,
                signal_params=signal_params,
            )
        
        # 3. Check stops first (before execution policies)
        if self.state.state != PositionStateType.NO_POSITION:
            stop_hit = self.state.check_stop_hit(candle["close"])
            if stop_hit:
                self._handle_stop_hit(timestamp, candle, stop_hit)
                return  # Exit early after stop hit
        
        # 4. Execute execution policies
        trade_events = self.execution_executor.execute(self.state, candle, signals)
        
        # 5. Process trade events
        for event in trade_events:
            self._process_trade_event(event, candle)
        
        # 6. Process entry/exit signals
        self._process_entry_exit_signals(signals, candle, timestamp)

    def _process_trade_event(self, event, candle: pd.Series) -> None:
        """Process a trade event from execution policy.

        Args:
            event: TradeEvent from execution policy
            candle: Current candle
        """
        from simulator.execution.base import TradeEventType
        
        if event.event_type == TradeEventType.STOP_CHANGE:
            # Record stop change
            self.ledger.record_stop_change(
                timestamp=event.timestamp,
                stop_price=event.price,
                reason=event.params.get("reason", "unknown"),
                params=event.params,
            )
        
        elif event.event_type == TradeEventType.PARTIAL_EXIT:
            # Handle partial exit
            if self.state.state != PositionStateType.NO_POSITION:
                # Create order intent
                order_intent = OrderIntent(
                    side="SELL" if self.state.state == PositionStateType.LONG else "BUY",
                    quantity=event.quantity,
                    timestamp=event.timestamp,
                )
                
                # Fill order - use current candle
                fill_event = self.fill_model.fill(order_intent, candle)
                
                # Update position size
                if self.state.state == PositionStateType.LONG:
                    self.state.size -= fill_event.quantity
                else:
                    self.state.size += fill_event.quantity
                
                # Record partial exit
                self.ledger.record_partial_exit(
                    timestamp=event.timestamp,
                    quantity=fill_event.quantity,
                    price=fill_event.fill_price,
                    reason=event.params.get("reason", "unknown"),
                    params=event.params,
                )
                
                logger.info(
                    f"Partial exit: {fill_event.quantity:.4f} @ {fill_event.fill_price:.4f}"
                )

    def _process_entry_exit_signals(
        self, signals: List[Signal], candle: pd.Series, timestamp: pd.Timestamp
    ) -> None:
        """Process ENTER and EXIT signals.

        Args:
            signals: List of signals
            candle: Current candle
            timestamp: Current timestamp
        """
        # Process EXIT signals first
        exit_signals = [s for s in signals if s.signal_type == SignalType.EXIT]
        if exit_signals and self.state.state != PositionStateType.NO_POSITION:
            signal = exit_signals[0]
            exit_price = signal.params.get("price", candle["close"])
            reason = signal.params.get("reason", "signal_exit")
            
            self._exit_position(timestamp, exit_price, reason)
        
        # Process ENTER signals
        enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
        if enter_signals and self.state.state == PositionStateType.NO_POSITION:
            signal = enter_signals[0]
            entry_price = signal.params.get("price", candle["close"])
            size = signal.params.get("size", self._calculate_default_size(entry_price))
            
            # Check risk limits before entering
            try:
                self._enter_position(timestamp, entry_price, size, signal.params, candle)
            except ValueError as e:
                logger.warning(f"Cannot enter position due to risk limits: {e}")
                # Record failed entry attempt
                signal_params = signal.params.copy() if signal.params else {}
                signal_params.update({"error": str(e), "blocked": True})
                if "mint" not in signal_params and "mint" in candle.index:
                    signal_params["mint"] = candle["mint"]
                
                self.ledger.record_signal(
                    timestamp=timestamp,
                    signal_type=signal.signal_type.value,
                    signal_params=signal_params,
                )

    def _enter_position(
        self,
        timestamp: pd.Timestamp,
        entry_price: float,
        size: float,
        signal_params: Dict[str, Any],
        candle: Optional[pd.Series] = None,
    ) -> None:
        """Enter a position.

        Args:
            timestamp: Entry timestamp
            entry_price: Entry price
            size: Position size
            signal_params: Signal parameters
            candle: Optional candle data (for fallback)
        """
        # Create order intent
        order_intent = OrderIntent(
            side="BUY",
            quantity=abs(size),
            timestamp=timestamp,
        )
        
        # Fill order - get candle row safely
        if timestamp in self.candles_df.index:
            candle_row = self.candles_df.loc[timestamp]
        elif candle is not None:
            # Fallback: use provided candle
            candle_row = candle
        else:
            # Last resort: use last available candle
            candle_row = self.candles_df.iloc[-1]
        fill_event = self.fill_model.fill(order_intent, candle_row)
        
        # Calculate costs
        entry_value = fill_event.quantity * fill_event.fill_price
        entry_fee = 0.0
        entry_slippage_cost = 0.0
        
        if self.apply_costs:
            # Calculate trading fees
            entry_fee = self.trading_fees.calculate_entry_fee(entry_value, is_maker=False)
            self.total_fees += entry_fee
            
            # Calculate slippage cost (difference from base price)
            base_price = candle_row.get("close", fill_event.fill_price)
            if fill_event.fill_price != base_price:
                entry_slippage_cost = abs(fill_event.fill_price - base_price) * fill_event.quantity
                self.total_slippage_cost += entry_slippage_cost
        
        # Update state (costs are already reflected in fill_price by fill model)
        # But we need to account for fees in capital
        self.state.enter_position(
            size=fill_event.quantity,
            entry_price=fill_event.fill_price,
            entry_timestamp=timestamp,
        )
        
        # Deduct fees from capital
        if self.apply_costs and entry_fee > 0:
            self.state.current_capital -= entry_fee
        
        # Set stops if provided
        if "stop_loss" in signal_params:
            self.state.set_stop_loss(signal_params["stop_loss"])
        
        if "take_profit" in signal_params:
            self.state.set_take_profit(signal_params["take_profit"])
        
        # Record events
        fill_params = fill_event.params.copy() if fill_event.params else {}
        if self.apply_costs:
            fill_params.update({
                "entry_fee": entry_fee,
                "entry_slippage_cost": entry_slippage_cost,
            })
        
        self.ledger.record_fill(
            timestamp=timestamp,
            side=fill_event.side,
            quantity=fill_event.quantity,
            price=fill_event.fill_price,
            params=fill_params,
        )
        
        self.ledger.record_position_enter(
            timestamp=timestamp,
            side=self.state.state.value,
            size=self.state.size,
            entry_price=self.state.entry_price,
        )
        
        logger.info(
            f"Entered {self.state.state.value} position: "
            f"{self.state.size:.4f} @ {self.state.entry_price:.4f}"
            + (f", fee: {entry_fee:.4f}" if self.apply_costs and entry_fee > 0 else "")
        )

    def _exit_position(
        self, timestamp: pd.Timestamp, exit_price: float, reason: str
    ) -> None:
        """Exit current position.

        Args:
            timestamp: Exit timestamp
            exit_price: Exit price
            reason: Exit reason
        """
        if self.state.state == PositionStateType.NO_POSITION:
            return
        
        # Create order intent
        order_intent = OrderIntent(
            side="SELL" if self.state.state == PositionStateType.LONG else "BUY",
            quantity=abs(self.state.size),
            timestamp=timestamp,
        )
        
        # Fill order - get candle row safely
        if timestamp in self.candles_df.index:
            candle_row = self.candles_df.loc[timestamp]
        else:
            # Fallback: use last candle
            candle_row = self.candles_df.iloc[-1]
        fill_event = self.fill_model.fill(order_intent, candle_row)
        
        # Calculate costs
        exit_value = fill_event.quantity * fill_event.fill_price
        exit_fee = 0.0
        exit_slippage_cost = 0.0
        
        if self.apply_costs:
            # Calculate trading fees
            exit_fee = self.trading_fees.calculate_exit_fee(exit_value, is_maker=False)
            self.total_fees += exit_fee
            
            # Calculate slippage cost
            base_price = candle_row.get("close", fill_event.fill_price)
            if fill_event.fill_price != base_price:
                exit_slippage_cost = abs(fill_event.fill_price - base_price) * fill_event.quantity
                self.total_slippage_cost += exit_slippage_cost
        
        # Exit position and get trade record
        trade_record = self.state.exit_position(
            exit_price=fill_event.fill_price,
            exit_timestamp=timestamp,
            reason=reason,
        )
        
        # Apply costs to P&L
        if self.apply_costs:
            # Adjust P&L for fees
            total_fees_for_trade = exit_fee  # Entry fee was already deducted
            trade_record["gross_pnl"] = trade_record["pnl"]
            trade_record["total_fees"] = total_fees_for_trade
            trade_record["net_pnl"] = trade_record["pnl"] - total_fees_for_trade
            trade_record["exit_fee"] = exit_fee
            trade_record["exit_slippage_cost"] = exit_slippage_cost
            
            # Deduct exit fee from capital
            if exit_fee > 0:
                self.state.current_capital -= exit_fee
        
        # Record events
        fill_params = fill_event.params.copy() if fill_event.params else {}
        if self.apply_costs:
            fill_params.update({
                "exit_fee": exit_fee,
                "exit_slippage_cost": exit_slippage_cost,
            })
        
        self.ledger.record_fill(
            timestamp=timestamp,
            side=fill_event.side,
            quantity=fill_event.quantity,
            price=fill_event.fill_price,
            params=fill_params,
        )
        
        self.ledger.record_position_exit(
            timestamp=timestamp,
            exit_price=fill_event.fill_price,
            pnl=trade_record.get("net_pnl", trade_record["pnl"]),
            reason=reason,
            params=trade_record,
        )
        
        logger.info(
            f"Exited position: {fill_event.fill_price:.4f}, "
            f"P&L: {trade_record.get('net_pnl', trade_record['pnl']):.2f} "
            f"({trade_record['pnl_pct']:.2%})"
            + (f", fee: {exit_fee:.4f}" if self.apply_costs and exit_fee > 0 else "")
        )

    def _handle_stop_hit(
        self, timestamp: pd.Timestamp, candle: pd.Series, stop_type: str
    ) -> None:
        """Handle stop being hit.

        Args:
            timestamp: Current timestamp
            candle: Current candle
            stop_type: Type of stop hit
        """
        # Determine exit price based on stop type
        if stop_type == "stop_loss":
            exit_price = self.state.stop_loss
        elif stop_type == "take_profit":
            exit_price = self.state.take_profit
        elif stop_type == "trailing_stop":
            exit_price = self.state.trailing_stop_price
        else:
            exit_price = candle["close"]
        
        # Record stop hit
        self.ledger.record_stop_hit(
            timestamp=timestamp,
            stop_type=stop_type,
            stop_price=exit_price,
        )
        
        # Exit position
        self._exit_position(timestamp, exit_price, f"stop_hit_{stop_type}")

    def _calculate_default_size(self, entry_price: float) -> float:
        """Calculate default position size.

        Args:
            entry_price: Entry price

        Returns:
            Position size
        """
        # Use 25% of capital by default
        position_value = self.state.current_capital * 0.25
        return position_value / entry_price

    def _finalize(self) -> Dict[str, Any]:
        """Finalize simulation and return results.

        Returns:
            Dictionary with simulation results
        """
        # Close any open position
        if self.state.state != PositionStateType.NO_POSITION:
            last_candle = self.candles_df.iloc[-1]
            last_timestamp = self.candles_df.index[-1]
            self._exit_position(
                timestamp=last_timestamp,
                exit_price=last_candle["close"],
                reason="simulation_end",
            )
        
        # Calculate summary statistics
        total_return = self.state.current_capital - self.initial_capital
        total_return_pct = total_return / self.initial_capital
        win_rate = (
            self.state.win_count / self.state.trade_count
            if self.state.trade_count > 0
            else 0.0
        )
        
        results = {
            "initial_capital": self.initial_capital,
            "final_capital": self.state.current_capital,
            "total_return": total_return,
            "total_return_pct": total_return_pct,
            "trade_count": self.state.trade_count,
            "win_count": self.state.win_count,
            "loss_count": self.state.loss_count,
            "win_rate": win_rate,
            "event_count": self.ledger.get_event_count(),
        }
        
        # Add cost metrics if costs are applied
        if self.apply_costs:
            results.update({
                "total_fees": self.total_fees,
                "total_slippage_cost": self.total_slippage_cost,
                "total_costs": self.total_fees + self.total_slippage_cost,
                "net_return": total_return - (self.total_fees + self.total_slippage_cost),
                "net_return_pct": (total_return - (self.total_fees + self.total_slippage_cost)) / self.initial_capital,
            })
        
        return results

    def save_events(self, output_path: Path) -> str:
        """Save event ledger to Parquet file.

        Args:
            output_path: Path to output file

        Returns:
            SHA256 fingerprint
        """
        metadata = {
            "initial_capital": str(self.initial_capital),
            "final_capital": str(self.state.current_capital),
            "trade_count": str(self.state.trade_count),
            "seed": str(self.seed) if self.seed else "None",
        }
        
        return self.ledger.save(output_path, metadata)

    def get_events_df(self) -> pd.DataFrame:
        """Get events as DataFrame.

        Returns:
            DataFrame with all events
        """
        return self.ledger.to_dataframe()
