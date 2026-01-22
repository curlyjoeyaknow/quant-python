# Execution Realism Assumptions

**Version**: 1.0  
**Last Updated**: January 22, 2026  
**Status**: Reference Documentation

---

## Purpose

This document explains all execution realism assumptions made by the QuantBot backtesting simulation engine. Understanding these assumptions is **critical** for interpreting backtest results correctly.

**Golden Rule**: Backtest results are **optimistic estimates**. Real trading will underperform due to factors not modeled here.

---

## Assumption Categories

### 1. Fill Execution Assumptions

#### 1.1 Fill Latency

**Default**: `fill_latency_ms = 0` (instant execution)

**Reality**: 50-200ms typical, 500ms+ during volatility

**Impact**:
- **Optimistic bias**: You get better entry/exit prices than reality
- **Example**: Alert fires at $1.00, price moves to $1.02 in 100ms
  - Simulated entry: $1.00 (instant)
  - Real entry: $1.02 (100ms delay)
  - Difference: 2% worse entry in reality

**Mitigation**:
- Use `LatencyFillModel` with realistic latency (100-200ms mean, 50ms std)
- Test with stress lane `latency_1` (1 candle delay = 5 minutes for 5m candles)

**RunSpec Configuration**:
```json
{
  "fill_model": {
    "plugin": "LatencyFill",
    "params": {
      "latency_ms_mean": 150.0,
      "latency_ms_std": 75.0
    }
  },
  "execution_assumptions": {
    "fill_latency_ms": 150
  }
}
```

#### 1.2 Slippage

**Default**: `slippage_bps = 0` (zero slippage)

**Reality**: 5-50 bps depending on liquidity, 100-500 bps for illiquid tokens

**Impact**:
- **Optimistic bias**: You get exact close price, reality has market impact
- **Example**: Close price = $1.00, order size = $10k
  - Simulated fill: $1.00 (zero slippage)
  - Real fill: $1.005 (50 bps slippage)
  - Difference: 0.5% worse execution in reality

**Mitigation**:
- Use `VolumeSlippageFill` with volume-based market impact
- Use `FixedSlippageFill` with conservative slippage (10-20 bps)

**RunSpec Configuration**:
```json
{
  "fill_model": {
    "plugin": "VolumeSlippageFill",
    "params": {
      "base_slippage_bps": 10.0,
      "volume_impact_factor": 0.0001
    }
  },
  "execution_assumptions": {
    "market_impact": "volume_based"
  }
}
```

#### 1.3 Trading Fees

**Default**: `base_fee_bps = 0` (zero fees)

**Reality**: 5-10 bps for crypto exchanges (0.05-0.10%)

**Impact**:
- **Optimistic bias**: Every trade is 10-20 bps worse in reality (round-trip)
- **Example**: 100 trades per month
  - Simulated: 0% fees = $0 cost
  - Real: 0.1% fees = $100 cost per $100k traded
  - Annual impact: 1.2% return difference

**Mitigation**:
- Set `base_fee_bps = 5` (0.05%) as minimum
- Consider higher fees (10 bps) for conservative estimates

**RunSpec Configuration**:
```json
{
  "execution_assumptions": {
    "base_fee_bps": 5
  }
}
```

#### 1.4 Partial Fills

**Default**: `partial_fills_enabled = false`

**Reality**: Large orders often fill partially, especially on illiquid tokens

**Impact**:
- **Optimistic bias**: You assume you can always fill entire position
- **Example**: Want to buy $50k of token with $20k daily volume
  - Simulated: Full $50k position
  - Real: Partial fill $15k, remaining $35k unfilled or delayed
  - Difference: Lower profits due to smaller position

**Mitigation**:
- Enable partial fills for illiquid tokens
- Check volume before order execution
- Use `liquidity_checks = true`

**RunSpec Configuration**:
```json
{
  "execution_assumptions": {
    "partial_fills_enabled": true,
    "liquidity_checks": true
  }
}
```

### 2. Market Microstructure Assumptions

#### 2.1 Front-Running

**Default**: `front_running_probability = 0.0` (no front-running)

**Reality**: Public alert channels have 10-30% front-running rate

**Impact**:
- **Optimistic bias**: Price moves against you before your order fills
- **Example**: Alert fires at $1.00
  - Simulated: You get $1.00 entry
  - Real: 20% chance bots front-run, price at $1.03 when you arrive
  - Expected entry: $1.006 (20% × 3% worse)

**Mitigation**:
- Model front-running with probability distribution
- Use stress lane with front-running enabled
- Prefer private/premium alert sources

**RunSpec Configuration**:
```json
{
  "execution_assumptions": {
    "front_running_probability": 0.2,
    "front_running_impact_bps": 300
  }
}
```

#### 2.2 Liquidity

**Default**: `liquidity_checks = false` (infinite liquidity)

**Reality**: Low-liquidity tokens have limited order book depth

**Impact**:
- **Optimistic bias**: Large orders assumed to fill at close price
- **Example**: Token with $10k daily volume, try to buy $50k
  - Simulated: Full fill at close price
  - Real: Cannot fill, or massive slippage (5-10%)

**Mitigation**:
- Enable liquidity checks
- Reject orders exceeding volume threshold
- Use volume-based slippage model

**RunSpec Configuration**:
```json
{
  "execution_assumptions": {
    "liquidity_checks": true,
    "max_order_size_pct_volume": 0.05
  }
}
```

### 3. Stop Loss Realism

#### 3.1 Stop Fill Gaps

**Default**: Stops fill at exact stop price

**Reality**: Stops often fill worse than stop price during gaps/volatility

**Impact**:
- **Optimistic bias**: Stop losses are more effective than reality
- **Example**: Stop at $0.95, price gaps to $0.85
  - Simulated: Fill at $0.95 (5% loss)
  - Real: Fill at $0.85 (15% loss)
  - Difference: 10% worse loss

**Mitigation**:
- Use stress lane `gap_model` (25% gap probability, 2x loss multiplier)
- Model gaps with historical gap statistics

**Stress Lane Configuration**:
```json
{
  "name": "gap_model",
  "stop_gap_prob": 0.25,
  "stop_gap_mult": 2.0
}
```

### 4. Timing Assumptions

#### 4.1 Alert Timing

**Assumption**: Alerts arrive at exact timestamp, execution starts immediately

**Reality**: 
- Alert delivery has latency (1-10 seconds)
- Order placement has latency (0.1-1 second)
- Order execution has latency (0.1-5 seconds)

**Total Latency**: 1-15 seconds typical, 30+ seconds during volatility

**Impact**:
- **Optimistic bias**: You enter at alert price, not price N seconds later
- **Example**: Alert at $1.00, 5 seconds later price is $1.05
  - Simulated: $1.00 entry (0% slippage)
  - Real: $1.05 entry (5% slippage from timing)

#### 4.2 Candle Timing

**Assumption**: Trades can execute at any point within candle

**Reality**: You only see candle data AFTER candle closes

**Impact**:
- **Lookahead bias**: You might use close price when you couldn't know it yet
- Mitigated by Time Fence API (prevents future access)

### 5. Order Types

#### 5.1 Market Orders Only

**Assumption**: All orders are market orders (fill immediately)

**Reality**: Limit orders might not fill, stop orders might gap

**Impact**:
- **Simplified model**: No partial fills, no unfilled orders
- **Reasonable**: Most backtests use market orders

#### 5.2 No Order Rejection

**Assumption**: All orders are accepted by exchange

**Reality**: Orders can be rejected (insufficient funds, halted token, etc.)

**Impact**:
- **Minor bias**: Rare in practice for simple strategies

---

## Realism Levels

The system categorizes simulation realism into 3 levels:

### Optimistic (Default)

**Settings**:
```json
{
  "fill_latency_ms": 0,
  "market_impact": "none",
  "base_fee_bps": 0,
  "front_running_probability": 0.0,
  "partial_fills_enabled": false,
  "liquidity_checks": false
}
```

**Use Case**: Quick strategy prototyping, relative comparisons

**Warning**: Results are **upper bound** on performance. Real trading will underperform by 10-30%.

### Realistic (Recommended)

**Settings**:
```json
{
  "fill_latency_ms": 150,
  "market_impact": "volume_based",
  "base_fee_bps": 5,
  "front_running_probability": 0.15,
  "partial_fills_enabled": true,
  "liquidity_checks": true
}
```

**Use Case**: Strategy evaluation before live deployment

**Expectation**: Results are **reasonable estimates**. Real trading will underperform by 5-15%.

### Pessimistic (Conservative)

**Settings**:
```json
{
  "fill_latency_ms": 300,
  "market_impact": "sqrt",
  "base_fee_bps": 10,
  "front_running_probability": 0.30,
  "partial_fills_enabled": true,
  "liquidity_checks": true,
  "stop_gap_prob": 0.30,
  "stop_gap_mult": 2.5
}
```

**Use Case**: Risk management, worst-case analysis

**Expectation**: Results are **conservative**. Real trading will likely outperform.

---

## Known Biases by Realism Level

### Optimistic (Default)

| Assumption | Reality | Estimated Bias |
|------------|---------|----------------|
| Zero latency | 50-200ms | +2-5% return |
| Zero slippage | 5-20 bps | +1-3% return |
| Zero fees | 5-10 bps | +1-2% return |
| No front-running | 10-30% front-run | +3-8% return |
| Infinite liquidity | Limited for small tokens | +5-15% return |
| **Total Optimistic Bias** | | **+12-33% return** |

### Realistic

| Assumption | Reality | Estimated Bias |
|------------|---------|----------------|
| 150ms latency | 50-200ms | +0-2% return |
| Volume slippage | Varies by token | +0-1% return |
| 5 bps fees | 5-10 bps | +0-1% return |
| 15% front-run | 10-30% front-run | +1-3% return |
| Liquidity checks | Imperfect model | +1-3% return |
| **Total Realistic Bias** | | **+2-10% return** |

### Pessimistic

| Assumption | Reality | Estimated Bias |
|------------|---------|----------------|
| 300ms latency | 50-200ms | -2-0% return |
| Sqrt market impact | Usually linear | -1-0% return |
| 10 bps fees | 5-10 bps | -1-0% return |
| 30% front-run | 10-30% front-run | -3-0% return |
| 30% gap prob | Varies | -5-0% return |
| **Total Pessimistic Bias** | | **-12-0% return** |

---

## Usage Guidelines

### For Strategy Development

Use **optimistic** settings for rapid iteration:
- Fast prototyping
- Relative strategy comparison
- Parameter space exploration

**Warning**: Results are upper bound. Discount by 15-30% for reality.

### For Strategy Evaluation

Use **realistic** settings for final evaluation:
- Pre-deployment validation
- Risk assessment
- Expected return estimates

**Warning**: Results are reasonable estimates. Discount by 5-15% for reality.

### For Risk Management

Use **pessimistic** settings for worst-case analysis:
- Stress testing
- Drawdown estimation
- Risk limits

**Expectation**: Real performance will likely be better, but prepare for this.

---

## Stress Lane Validation

The optimization workflow validates champions across multiple stress lanes:

| Lane | Fee (bps) | Slippage (bps) | Latency | Gap Model | Purpose |
|------|-----------|----------------|---------|-----------|---------|
| **baseline** | 50 | 100 | 0 | 15%/1.5x | Standard realistic |
| **worse** | 75 | 150 | 0 | 20%/1.75x | Elevated costs |
| **ugly** | 100 | 200 | 0 | 25%/2.0x | Extreme slippage |
| **latency_1** | 50 | 100 | 1 candle | 15%/1.5x | Entry delay |
| **gap_model** | 50 | 100 | 0 | 30%/2.5x | Stop gaps |
| **adversarial** | 100 | 300 | 1 candle | 40%/3.0x | Worst case |

**Maximin Selection**: Winner = champion with best worst-case performance (min of all lane scores)

This ensures strategies are **robust** and **anti-fragile**.

---

## How to Use This Document

### When Running Backtests

1. **Choose realism level** based on your use case
2. **Document assumptions** in RunSpec
3. **Review known biases** in artifacts.json
4. **Discount results** appropriately for decision-making

### When Comparing Strategies

1. **Use same realism level** for all comparisons
2. **Focus on relative performance**, not absolute returns
3. **Validate with stress lanes** to check robustness

### When Deploying to Live Trading

1. **Always use realistic or pessimistic settings** for final validation
2. **Run stress lane validation** before deployment
3. **Monitor actual vs expected performance** to calibrate assumptions
4. **Update assumptions** based on live data

---

## Artifact Integration

All runs include execution assumptions in `artifacts.json`:

```json
{
  "execution_assumptions": {
    "fill_latency_ms": 0,
    "market_impact": "none",
    "front_running_probability": 0.0,
    "partial_fills_enabled": false,
    "liquidity_checks": false,
    "base_fee_bps": 0,
    "known_biases": [
      "Fill latency: 0ms (actual: 50-200ms)",
      "Market impact: none (actual: depends on order size)",
      "Fees: 0 bps (actual: 5-10 bps)",
      "Front-running: 0% (actual: depends on alert source)"
    ],
    "realism_level": "optimistic"
  }
}
```

This provides **complete transparency** for every backtest result.

---

## Future Improvements

### Planned Enhancements

1. **Historical slippage modeling** - Use actual transaction data to model realistic slippage
2. **Order book simulation** - Model limit order book dynamics
3. **Gas/priority fees** - Model blockchain-specific execution costs
4. **MEV modeling** - Model maximal extractable value (sandwich attacks, etc.)
5. **Exchange-specific fees** - Model fee tiers and maker/taker differences

### Research Needed

1. **Front-running statistics** - Measure actual front-running rates per alert source
2. **Execution delay statistics** - Measure actual latency distributions
3. **Slippage by liquidity** - Model relationship between liquidity and slippage
4. **Gap statistics** - Measure historical gap frequencies and magnitudes

---

## References

- **Research**: "The Cost of Latency in High-Frequency Trading" (Moallemi & Saglam, 2017)
- **Industry Data**: Crypto exchange fee schedules (Binance, Coinbase, etc.)
- **Best Practices**: "Evaluating Trading Strategies" (Aronson, 2006)

---

## Conclusion

**Key Takeaway**: All backtests have assumptions. Document them. Understand them. Discount results appropriately.

The default settings are **optimistic** (upper bound on performance). For deployment decisions, always use **realistic** or **pessimistic** settings and validate with stress lanes.

**Reality Check Formula**:
```
Expected Real Return = Backtest Return × (1 - Bias Discount)

Optimistic:  Real Return ≈ Backtest × 0.75  (25% discount)
Realistic:   Real Return ≈ Backtest × 0.90  (10% discount)
Pessimistic: Real Return ≈ Backtest × 1.05  (5% upside)
```

When in doubt, be more conservative. It's better to underestimate and be pleasantly surprised than overestimate and face losses.

