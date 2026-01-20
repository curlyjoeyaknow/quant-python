# Lint Contracts: Static Analysis Enforcement

**Version**: 1.0  
**Last Updated**: 2024  
**Purpose**: Document ESLint rules that enforce architectural contracts

## Overview

ESLint rules enforce contracts at compile time, preventing violations before code reaches production. This document describes the rules and their rationale.

## Contract Enforcement Rules

### 1. Simulation-Only Boundary

#### No Live Trading Dependencies

**Rule**: `no-restricted-imports`

**Enforced**: Forbidden imports of:
- `@solana/web3.js` - Solana blockchain client
- `ethers` - Ethereum library
- `web3` - Web3 library
- `@solana/spl-token` - Solana token library
- `@solana/wallet-adapter-*` - Wallet adapters
- Any module matching `**/wallet/**`, `**/signing/**`, `**/transaction/**`

**Rationale**: This is a simulation-only platform. No live trading, signing, or transaction sending should be possible.

**Example Violation**:
```typescript
// ❌ FORBIDDEN
import { Connection, Keypair } from '@solana/web3.js';

// ✅ ALLOWED
import type { AlertPort } from '@backtesting-platform/core';
```

#### No Network Dependencies in Core

**Rule**: `no-restricted-imports`

**Enforced**: Forbidden imports of:
- `axios` - Use injected HTTP client
- `node-fetch` - Use injected HTTP client

**Rationale**: Core logic should not have direct network dependencies. Use dependency injection for HTTP clients.

**Example Violation**:
```typescript
// ❌ FORBIDDEN in core modules
import axios from 'axios';

// ✅ ALLOWED (use injected client)
interface HttpClient {
  get(url: string): Promise<Response>;
}
```

### 2. Determinism Enforcement

#### No Date.now() Without Injection

**Rule**: `no-restricted-syntax`

**Enforced**: Forbidden use of `Date.now()` directly

**Rationale**: `Date.now()` is non-deterministic. Use injected `ClockPort` for deterministic time.

**Example Violation**:
```typescript
// ❌ FORBIDDEN
const now = Date.now();

// ✅ ALLOWED
class MyService {
  constructor(private clock: ClockPort) {}
  
  getCurrentTime(): number {
    return this.clock.nowMs(); // Deterministic
  }
}
```

#### No Math.random() Without Injection

**Rule**: `no-restricted-syntax`

**Enforced**: Forbidden use of `Math.random()` directly

**Rationale**: `Math.random()` is non-deterministic. Use injected `RngPort` or seeded random for determinism.

**Example Violation**:
```typescript
// ❌ FORBIDDEN
const random = Math.random();

// ✅ ALLOWED
class MyService {
  constructor(private rng: RngPort) {}
  
  getRandom(): number {
    return this.rng.random(); // Deterministic with seed
  }
}
```

#### No setTimeout/setInterval

**Rule**: `no-restricted-syntax`

**Enforced**: Forbidden use of `setTimeout` and `setInterval`

**Rationale**: Time-based callbacks are non-deterministic. Use deterministic time progression in simulation.

**Example Violation**:
```typescript
// ❌ FORBIDDEN
setTimeout(() => {
  // Do something
}, 1000);

// ✅ ALLOWED (deterministic time progression)
for (const candle of candles) {
  processCandle(candle);
  // Time progresses deterministically through candles
}
```

### 3. Ports/Adapters Boundaries

#### Core Cannot Import Adapters

**Rule**: `import/no-restricted-paths`

**Enforced**: 
- `packages/core/**/*` cannot import from `packages/storage/**/*`
- `packages/core/**/*` cannot import from `packages/backtest/**/*`

**Rationale**: Core logic should be pure and not depend on infrastructure adapters. Use ports/interfaces instead.

**Example Violation**:
```typescript
// ❌ FORBIDDEN in packages/core
import { ClickHouseReader } from '@backtesting-platform/storage';

// ✅ ALLOWED (use port interface)
import type { OhlcvPort } from '@backtesting-platform/core';
```

#### Simulator Cannot Import CLI

**Rule**: `import/no-restricted-paths`

**Enforced**: `packages/simulator/**/*` cannot import from `packages/cli/**/*`

**Rationale**: Simulator is pure logic and should not depend on CLI composition.

**Example Violation**:
```typescript
// ❌ FORBIDDEN in packages/simulator
import { createCLI } from '@backtesting-platform/cli';

// ✅ ALLOWED (CLI imports simulator, not vice versa)
```

### 4. Type Safety

#### No `any` Type

**Rule**: `@typescript-eslint/no-explicit-any`

**Enforced**: Forbidden use of `any` type (except in tests)

**Rationale**: Type safety is critical for contract enforcement. Use proper types or `unknown`.

**Example Violation**:
```typescript
// ❌ FORBIDDEN
function process(data: any): any {
  return data;
}

// ✅ ALLOWED
function process<T>(data: T): T {
  return data;
}

// ✅ ALLOWED in tests
test('example', () => {
  const data: any = { test: true }; // OK in tests
});
```

#### Explicit Return Types

**Rule**: `@typescript-eslint/explicit-function-return-type`

**Enforced**: Public functions must have explicit return types

**Rationale**: Explicit types make contracts clear and catch errors early.

**Example Violation**:
```typescript
// ❌ FORBIDDEN (public function)
export function calculateMetrics(data: Data): {  // Missing return type
  return { total: 0 };
}

// ✅ ALLOWED
export function calculateMetrics(data: Data): Metrics {
  return { total: 0 };
}
```

### 5. Import Organization

#### Consistent Import Order

**Rule**: `import/order`

**Enforced**: Imports must be ordered: builtin → external → internal → parent → sibling → index

**Rationale**: Consistent import order improves readability and prevents circular dependencies.

**Example**:
```typescript
// ✅ CORRECT ORDER
import { join } from 'path';                    // builtin
import { DateTime } from 'luxon';                // external
import type { AlertPort } from '@backtesting-platform/core';  // internal
import { PythonEngine } from '../utils';         // parent
import { helper } from './helper';               // sibling
import { types } from './types';                 // index
```

## Rule Configuration

### ESLint Config Location

- **Root**: `.eslintrc.json`
- **Extends**: TypeScript ESLint recommended rules
- **Plugins**: `@typescript-eslint`, `import`, `no-restricted-imports`

### Test File Overrides

Test files (`**/*.test.ts`, `**/*.spec.ts`) have relaxed rules:
- `@typescript-eslint/no-explicit-any`: Off (tests need flexibility)
- `@typescript-eslint/explicit-function-return-type`: Off (test functions)

### Custom Rules

For complex boundary checks, consider creating custom ESLint rules:
- `no-core-imports-from-adapters`
- `no-simulation-imports-from-cli`
- `require-clock-injection`

## Enforcement Strategy

### Pre-commit Hooks

Run ESLint before commits:
```bash
npm run lint
```

### CI/CD

Fail builds on ESLint errors:
```yaml
# .github/workflows/ci.yml
- run: npm run lint
```

### IDE Integration

Configure IDE to show ESLint errors in real-time:
- VS Code: ESLint extension
- WebStorm: Built-in ESLint support

## Violation Resolution

### Common Violations and Fixes

#### Violation: `Date.now()` used
**Fix**: Inject `ClockPort` and use `clock.nowMs()`

#### Violation: `Math.random()` used
**Fix**: Inject `RngPort` or use seeded random from RunSpec

#### Violation: Import from adapter in core
**Fix**: Use port interface instead of concrete adapter

#### Violation: `any` type used
**Fix**: Use proper type or `unknown` with type guards

## Future Enhancements

### Custom ESLint Rules

Consider creating custom rules for:
- Plugin purity checks (no I/O, no globals)
- Time Fence API usage (prevent future data access)
- Schema validation at boundaries

### TypeScript Compiler Checks

Use TypeScript compiler options:
- `strict: true` - Enable all strict checks
- `noImplicitAny: true` - Prevent implicit any
- `strictNullChecks: true` - Strict null checking

## Related Documents

- [Test Strategy](./test_strategy.md) - Test-based contract enforcement
- [Architecture](./architecture.md) - Overall architecture (if exists)
- [Contracts](./contracts.md) - Contract definitions (if exists)

