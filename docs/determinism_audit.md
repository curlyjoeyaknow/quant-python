# Determinism Audit Report

## Overview
This document tracks determinism compliance across the codebase, focusing on:
- Dictionary iteration order
- Random number generation
- Floating point operations
- Sorting operations

## Dictionary Iteration

### ✅ Deterministic (Sorted)
1. **simulator/optimization/clustering.py:50** - `sorted(params_list[0].keys())`
2. **simulator/optimization/clustering.py:220** - `sorted(cluster_trials[0].params.keys())`

### ⚠️ Needs Review
1. **cli/main.py:196** - `for key, value in summary.get("run_metadata", {}).items()`
   - **Issue**: Dictionary iteration order not guaranteed
   - **Fix**: Should sort keys for deterministic output

2. **cli/main.py:204** - `for key, value in summary.get("capital", {}).items()`
   - **Issue**: Dictionary iteration order not guaranteed
   - **Fix**: Should sort keys for deterministic output

3. **cli/main.py:212** - `for key, value in summary.get("metrics", {}).items()`
   - **Issue**: Dictionary iteration order not guaranteed
   - **Fix**: Should sort keys for deterministic output

4. **simulator/optimization/constraints.py:294** - `for key, value in constraints_dict.items()`
   - **Issue**: Dictionary iteration order not guaranteed
   - **Fix**: Should sort keys for deterministic output

5. **simulator/events.py:423** - `{**existing_metadata, **{k.encode(): v.encode() for k, v in file_metadata.items()}}`
   - **Issue**: Dictionary comprehension order depends on input dict order
   - **Fix**: Sort file_metadata.items() before iteration

## Random Number Generation

### ✅ Deterministic (Seed-Controlled)
1. **simulator/replay.py:56** - `seed: Optional[int] = None`
   - Seed parameter exists in simulator

### ⚠️ Needs Verification
1. Need to verify all random operations use seed
2. Need to check numpy.random, random module usage
3. Need to verify fill models use seed for stochastic operations

## Floating Point Operations

### ✅ Deterministic
1. **contracts/rounding.py** - New module with explicit rounding rules
   - round_price(), round_quantity(), round_metric(), etc.

### ⚠️ Needs Application
1. Need to apply rounding rules to all P&L calculations
2. Need to apply rounding rules to all price/quantity calculations
3. Need to verify metrics use rounding rules

## Sorting Operations

### ✅ Deterministic
1. **adapters/clickhouse_reader.py:207** - `sorted(tokens)` - Explicit sort
2. **adapters/clickhouse_reader.py:293** - `sorted(tokens)` - Explicit sort
3. **simulator/replay.py:75** - `candles_df.sort_index()` - Explicit sort
4. **simulator/replay.py:76** - `features_df.sort_index()` - Explicit sort
5. **simulator/events.py:343** - `df.sort_values("timestamp")` - Explicit sort

## Recommendations

### Priority Fixes
1. **Fix CLI output ordering**: Sort dictionary keys when iterating for display
2. **Fix metadata ordering**: Sort file_metadata.items() before encoding
3. **Verify seed usage**: Audit all random operations use seed
4. **Apply rounding rules**: Use rounding module in all financial calculations

### Best Practices
1. Always use `sorted(dict.keys())` or `sorted(dict.items())` for deterministic iteration
2. Always use seed for random operations: `random.Random(seed)` or `numpy.random.seed(seed)`
3. Always use rounding module for financial calculations
4. Always use explicit sorting with key parameter for stable sorts

