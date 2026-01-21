"""Tests for Truth Layer path metrics computation."""

import pandas as pd
import pytest
from datetime import datetime, timedelta, timezone

from contracts.schemas import Alert
from simulator.path_metrics import TruthLayerMetrics


class TestTruthLayerMetrics:
    """Tests for TruthLayerMetrics class."""

    def test_initialization(self):
        """Test TruthLayerMetrics initialization."""
        computer = TruthLayerMetrics()
        assert computer.multiples == [2.0, 3.0, 4.0, 5.0, 10.0]

    def test_compute_alert_path_metrics_2x_hit(self):
        """Test computing path metrics when 2x is hit."""
        computer = TruthLayerMetrics()

        # Create test alert
        alert = Alert(
            id="test_alert_1",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create test candles (price goes from 100 to 210, hitting 2x)
        candles_data = []
        base_time = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
        for i in range(12):
            candles_data.append({
                "timestamp": base_time + timedelta(minutes=5 * i),
                "open": 100 + i * 10,
                "high": 100 + i * 10 + 5,
                "low": 100 + i * 10 - 5,
                "close": 100 + i * 10,
                "volume": 1000,
                "mint": "SOL",
            })

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["alert_id"] == "test_alert_1"
        assert metrics["mint"] == "SOL"
        assert metrics["entry_price"] == 100.0
        assert metrics["hit_2x"] is True  # Price reached 200+ (high of candle 10 = 205)
        assert metrics["max_multiple"] >= 2.0
        assert metrics["time_to_2x"] is not None

    def test_compute_alert_path_metrics_no_2x(self):
        """Test computing path metrics when 2x is not hit."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_2",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create test candles (price stays below 2x)
        candles_data = []
        base_time = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
        for i in range(10):
            candles_data.append({
                "timestamp": base_time + timedelta(minutes=5 * i),
                "open": 100 + i * 5,
                "high": 100 + i * 5 + 2,
                "low": 100 + i * 5 - 2,
                "close": 100 + i * 5,
                "volume": 1000,
                "mint": "SOL",
            })

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["hit_2x"] is False
        assert metrics["time_to_2x"] is None
        assert metrics["max_multiple"] < 2.0

    def test_compute_alert_path_metrics_drawdown(self):
        """Test drawdown calculation."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_3",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create test candles with drawdown
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "SOL"},
            {"timestamp": datetime(2024, 1, 1, 12, 5, tzinfo=timezone.utc), "open": 100, "high": 110, "low": 90, "close": 95, "volume": 1000, "mint": "SOL"},
            {"timestamp": datetime(2024, 1, 1, 12, 10, tzinfo=timezone.utc), "open": 95, "high": 100, "low": 80, "close": 85, "volume": 1000, "mint": "SOL"},
        ]

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["max_drawdown"] < 0  # Should be negative
        assert metrics["max_drawdown"] <= -0.2  # At least -20% (80/100 - 1)

    def test_compute_alert_path_metrics_ath_atl(self):
        """Test ATH/ATL tracking."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_4",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create test candles with clear ATH and ATL
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "SOL"},
            {"timestamp": datetime(2024, 1, 1, 12, 5, tzinfo=timezone.utc), "open": 100, "high": 150, "low": 90, "close": 140, "volume": 1000, "mint": "SOL"},  # ATH
            {"timestamp": datetime(2024, 1, 1, 12, 10, tzinfo=timezone.utc), "open": 140, "high": 145, "low": 50, "close": 60, "volume": 1000, "mint": "SOL"},  # ATL
        ]

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["ath"] == 150.0
        assert metrics["atl"] == 50.0
        assert metrics["max_multiple"] == 1.5  # 150/100

    def test_compute_alert_path_metrics_transitions(self):
        """Test transition tracking (2x->3x, etc.)."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_5",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create test candles that hit 2x, 3x, 4x
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "SOL"},
            {"timestamp": datetime(2024, 1, 1, 12, 5, tzinfo=timezone.utc), "open": 100, "high": 200, "low": 100, "close": 195, "volume": 1000, "mint": "SOL"},  # 2x
            {"timestamp": datetime(2024, 1, 1, 12, 10, tzinfo=timezone.utc), "open": 195, "high": 300, "low": 190, "close": 290, "volume": 1000, "mint": "SOL"},  # 3x
            {"timestamp": datetime(2024, 1, 1, 12, 15, tzinfo=timezone.utc), "open": 290, "high": 400, "low": 280, "close": 390, "volume": 1000, "mint": "SOL"},  # 4x
        ]

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["hit_2x"] is True
        assert metrics["hit_3x"] is True
        assert metrics["hit_4x"] is True
        assert metrics["hit_5x"] is False
        assert metrics["num_transitions"] >= 2  # At least 2x->3x and 3x->4x
        assert "2.0x->3.0x" in metrics["transitions"]

    def test_compute_alert_path_metrics_no_future_candles(self):
        """Test handling of alerts with no future candles."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_6",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create candles all before alert time
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 11, 0, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "SOL"},
        ]

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions - should return empty metrics
        assert metrics["entry_price"] is None
        assert metrics["ath"] is None
        assert metrics["hit_2x"] is False

    def test_compute_truth_layer_multiple_alerts(self):
        """Test computing Truth Layer for multiple alerts."""
        computer = TruthLayerMetrics()

        # Create test alerts
        alerts_data = [
            {
                "id": "alert_1",
                "caller_name": "Caller1",
                "mint": "SOL",
                "alert_timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
                "side": "buy",
                "raw_payload": {},
            },
            {
                "id": "alert_2",
                "caller_name": "Caller1",
                "mint": "ETH",
                "alert_timestamp": datetime(2024, 1, 1, 13, 0, tzinfo=timezone.utc),
                "side": "buy",
                "raw_payload": {},
            },
        ]
        alerts_df = pd.DataFrame(alerts_data)

        # Create test candles for both tokens
        candles_data = []
        for token in ["SOL", "ETH"]:
            base_time = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
            for i in range(20):
                candles_data.append({
                    "timestamp": base_time + timedelta(minutes=5 * i),
                    "open": 100 + i * 10,
                    "high": 100 + i * 10 + 5,
                    "low": 100 + i * 10 - 5,
                    "close": 100 + i * 10,
                    "volume": 1000,
                    "mint": token,
                })

        candles_df = pd.DataFrame(candles_data)

        # Compute Truth Layer
        truth_df = computer.compute_truth_layer(alerts_df, candles_df)

        # Assertions
        assert len(truth_df) == 2
        assert "alert_1" in truth_df["alert_id"].values
        assert "alert_2" in truth_df["alert_id"].values
        assert truth_df["hit_2x"].sum() >= 1  # At least one should hit 2x

    def test_compute_truth_layer_with_lookforward_window(self):
        """Test Truth Layer with lookforward window."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_7",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create candles spanning 10 days
        candles_data = []
        base_time = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
        for i in range(100):
            candles_data.append({
                "timestamp": base_time + timedelta(hours=i),
                "open": 100 + i * 5,
                "high": 100 + i * 5 + 10,
                "low": 100 + i * 5 - 10,
                "close": 100 + i * 5,
                "volume": 1000,
                "mint": "SOL",
            })

        candles_df = pd.DataFrame(candles_data)

        # Compute with 2-day lookforward window
        metrics = computer.compute_alert_path_metrics(
            alert, candles_df, lookforward_window=timedelta(days=2)
        )

        # Should only analyze first 48 hours (2 days)
        assert metrics["alert_id"] == "test_alert_7"
        # Max multiple should be limited by 2-day window
        assert metrics["max_multiple"] < 5.0  # Would be much higher without window

    def test_empty_metrics(self):
        """Test _empty_metrics returns correct structure."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_8",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        empty = computer._empty_metrics(alert)

        # Check all required fields are present
        assert empty["alert_id"] == "test_alert_8"
        assert empty["entry_price"] is None
        assert empty["hit_2x"] is False
        assert empty["hit_3x"] is False
        assert empty["time_to_2x"] is None
        assert empty["transitions"] == ""

    def test_compute_truth_layer_empty_alerts(self):
        """Test Truth Layer with empty alerts DataFrame."""
        computer = TruthLayerMetrics()

        alerts_df = pd.DataFrame(columns=["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"])
        candles_df = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume", "mint"])

        truth_df = computer.compute_truth_layer(alerts_df, candles_df)

        assert truth_df.empty or len(truth_df) == 0

    def test_compute_truth_layer_missing_candles_for_mint(self):
        """Test Truth Layer when candles are missing for a mint."""
        computer = TruthLayerMetrics()

        # Create alert for SOL
        alerts_data = [
            {
                "id": "alert_1",
                "caller_name": "Caller1",
                "mint": "SOL",
                "alert_timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
                "side": "buy",
                "raw_payload": {},
            },
        ]
        alerts_df = pd.DataFrame(alerts_data)

        # Create candles only for ETH (not SOL)
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 12, 5, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "ETH"},
        ]
        candles_df = pd.DataFrame(candles_data)

        # Compute Truth Layer
        truth_df = computer.compute_truth_layer(alerts_df, candles_df)

        # Should return empty metrics for the alert
        assert len(truth_df) == 1
        assert truth_df.iloc[0]["entry_price"] is None

    def test_multiple_transitions(self):
        """Test tracking of multiple transitions."""
        computer = TruthLayerMetrics()

        alert = Alert(
            id="test_alert_9",
            caller_name="TestCaller",
            mint="SOL",
            alert_timestamp=datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
            side="buy",
        )

        # Create candles that hit 2x, 3x, 4x, 5x
        candles_data = [
            {"timestamp": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc), "open": 100, "high": 105, "low": 95, "close": 100, "volume": 1000, "mint": "SOL"},
            {"timestamp": datetime(2024, 1, 1, 12, 5, tzinfo=timezone.utc), "open": 100, "high": 200, "low": 100, "close": 200, "volume": 1000, "mint": "SOL"},  # 2x
            {"timestamp": datetime(2024, 1, 1, 12, 10, tzinfo=timezone.utc), "open": 200, "high": 300, "low": 200, "close": 300, "volume": 1000, "mint": "SOL"},  # 3x
            {"timestamp": datetime(2024, 1, 1, 12, 15, tzinfo=timezone.utc), "open": 300, "high": 400, "low": 300, "close": 400, "volume": 1000, "mint": "SOL"},  # 4x
            {"timestamp": datetime(2024, 1, 1, 12, 20, tzinfo=timezone.utc), "open": 400, "high": 500, "low": 400, "close": 500, "volume": 1000, "mint": "SOL"},  # 5x
        ]

        candles_df = pd.DataFrame(candles_data)

        # Compute metrics
        metrics = computer.compute_alert_path_metrics(alert, candles_df)

        # Assertions
        assert metrics["hit_2x"] is True
        assert metrics["hit_3x"] is True
        assert metrics["hit_4x"] is True
        assert metrics["hit_5x"] is True
        assert metrics["num_transitions"] >= 3
        assert "2.0x->3.0x" in metrics["transitions"]
        assert "3.0x->4.0x" in metrics["transitions"]
        assert "4.0x->5.0x" in metrics["transitions"]

