import { DateTime } from 'luxon';
import { join } from 'path';
import type { AlertPort, OhlcvPort, ClockPort } from '@backtesting-platform/core';
import type { BacktestRequest, BacktestResult } from './types.js';
import { PythonEngine } from '@backtesting-platform/utils';

/**
 * BacktestExecutor
 * TypeScript ORCHESTRATOR - coordinates Python core execution
 * Python does the actual work, TypeScript orchestrates
 */
export class BacktestExecutor {
  private pythonEngine: PythonEngine;

  constructor(
    private alertPort: AlertPort,
    private ohlcvPort: OhlcvPort,
    private clock: ClockPort,
    pythonPath?: string
  ) {
    this.pythonEngine = new PythonEngine(pythonPath);
  }

  /**
   * Execute backtest
   * TypeScript orchestrates, Python executes
   */
  async execute(request: BacktestRequest): Promise<BacktestResult> {
    const startTime = this.clock.nowMs();
    const runId = request.runId || this.generateRunId();

    // Load alerts (already provided in request)
    const alerts = request.alerts;

    // Extract unique token addresses
    const tokenAddresses = [...new Set(alerts.map((a) => a.mint))];

    // Load OHLCV data for all tokens (TypeScript adapter)
    const candlesMap = await this.ohlcvPort.getCandlesForTokens(tokenAddresses, {
      chain: 'sol', // Default, should be parameterized
      interval: request.interval as any,
      dateRange: request.dateRange,
    });

    // Convert candles to format Python expects
    const candlesMapForPython: Record<string, unknown[]> = {};
    for (const [token, candles] of candlesMap.entries()) {
      candlesMapForPython[token] = candles.map((c) => ({
        timestamp: c.timestamp.toISO(),
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
        volume: c.volume,
        tokenAddress: c.tokenAddress,
        chain: c.chain,
        interval: c.interval,
      }));
    }

    // Convert alerts to JSON format
    const alertsForPython = alerts.map((a) => ({
      id: a.id,
      callerName: a.callerName,
      mint: a.mint,
      alertTimestamp: a.alertTimestamp.toISO(),
      side: a.side,
      rawPayload: a.rawPayload,
      createdAt: a.createdAt.toISO(),
    }));

    // Execute Python backtest engine
    // Path relative to project root
    const pythonScriptPath = join(process.cwd(), 'python', 'scripts', 'run_backtest.py');
    
    const pythonResult = await this.pythonEngine.runScript<{
      runId: string;
      metrics: Record<string, number>;
      trades: Array<{
        id?: string;
        alertId: string;
        tokenAddress: string;
        entryTimestamp: string;
        exitTimestamp: string;
        entryPrice: number;
        exitPrice: number;
        size: number;
        pnl: number;
        pnlPercent: number;
        fees: number;
        exitReason: string;
      }>;
      artifactPaths?: {
        run: string;
        alerts: string[];
        tokens: string[];
        trades: string[];
      };
    }>(
      pythonScriptPath,
      {
        alerts: alertsForPython,
        candlesMap: candlesMapForPython,
        strategyConfig: request.strategy,
        runId,
      }
    );

    const executionTime = this.clock.nowMs() - startTime;

    // Convert Python result to TypeScript format
    const result: BacktestResult = {
      runId: pythonResult.runId || runId,
      metrics: pythonResult.metrics as any,
      trades: pythonResult.trades.map((t) => ({
        id: t.id || `trade-${runId}-${t.alertId}`,
        alertId: t.alertId,
        tokenAddress: t.tokenAddress,
        entryTimestamp: DateTime.fromISO(t.entryTimestamp),
        exitTimestamp: DateTime.fromISO(t.exitTimestamp),
        entryPrice: t.entryPrice,
        exitPrice: t.exitPrice,
        size: t.size,
        pnl: t.pnl,
        pnlPercent: t.pnlPercent,
        fees: t.fees,
        exitReason: t.exitReason as any,
      })),
      executionTime,
      artifactPaths: pythonResult.artifactPaths || {
        run: '',
        alerts: [],
        tokens: [],
        trades: [],
      },
    };

    return result;
  }

  /**
   * Generate unique run ID
   */
  private generateRunId(): string {
    const timestamp = this.clock.nowMs();
    const random = Math.random().toString(36).substring(2, 8);
    return `run-${timestamp}-${random}`;
  }
}

