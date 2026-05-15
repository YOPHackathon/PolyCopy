import type { SimulationResult } from "../types/simulation";
import type { Bettor } from "../types/bettor";

export const MOCK_BETTOR: Bettor = {
  id: "0x123...abc",
  username: "PolyWhale_99",
  walletAddress: "0x1234567890abcdef1234567890abcdef12345678",
  rank: 5,
  tags: [
    { name: "High Volume", weight: 0.9 },
    { name: "Political Maven", weight: 0.8 },
    { name: "Consistent", weight: 0.7 }
  ],
  metrics: {
    realizedPnl: 45200,
    unrealizedPnl: 1250,
    roi: 18.5,
    winRate: 64.2,
    volume: 1250000
  }
};

export const MOCK_SIMULATION_RESULT: SimulationResult = {
  simulationId: "sim_abc_123",
  settings: {
    periodDays: 14,
    startingBalance: 1000,
    amountPerBet: 50,
    delaySeconds: 60,
    includeFees: true,
    maxSlippage: 0.02
  },
  bettor: MOCK_BETTOR,
  summary: {
    startingBalance: 1000,
    endingBalance: 1145.50,
    cashRemaining: 845.50,
    openPositionsValue: 300,
    totalPnl: 145.50,
    realizedPnl: 120.20,
    unrealizedPnl: 25.30,
    bettorNormalizedPnl: 185.00,
    copyGap: -39.50,
    roi: 14.55,
    bettorNormalizedRoi: 18.50,
    roiGap: -3.95,
    copiedBets: 24,
    skippedBets: 2,
    resolvedWins: 15,
    resolvedLosses: 7,
    openBets: 2,
    winRate: 68.18,
    totalFees: 12.40,
    averageFee: 0.52,
    totalSlippageCost: 8.20,
    averageSlippage: 0.003,
    worstSlippage: 0.015,
    bestSlippage: 0,
    maxDrawdown: 45.20,
    dailyVolatility: 12.50,
    perBetReturnStdDev: 4.20,
    bestBetPnl: 35.00,
    worstBetPnl: -15.00,
    bestDayPnl: 42.10,
    worstDayPnl: -12.50,
    profitFactor: 2.1,
    averagePnlPerBet: 6.06,
    medianPnlPerBet: 4.50
  },
  charts: {
    realizedPnl: Array.from({ length: 14 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      value: 120 - i * 8 + Math.random() * 5
    })).reverse(),
    unrealizedPnl: Array.from({ length: 14 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      value: 25 + Math.sin(i) * 10
    })).reverse(),
    portfolioValue: Array.from({ length: 14 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      value: 1000 + i * 10 + Math.random() * 20
    })),
    bettorVsCopyPnl: Array.from({ length: 14 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      bettorPnl: 10 + i * 15,
      copyPnl: 8 + i * 12
    })),
    slippageImpact: Array.from({ length: 10 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      sourceTradeId: `Trade ${i + 1}`,
      bettorPrice: 0.50,
      copyPrice: 0.51,
      slippage: 0.01
    })),
    delaySensitivity: [
      { delaySeconds: 0, finalPnl: 185, copyGap: 0 },
      { delaySeconds: 30, finalPnl: 170, copyGap: -15 },
      { delaySeconds: 60, finalPnl: 145.5, copyGap: -39.5 },
      { delaySeconds: 300, finalPnl: 110, copyGap: -75 },
      { delaySeconds: 600, finalPnl: 85, copyGap: -100 }
    ],
    pnlDistribution: [
      { bucket: "-20 to -10", count: 2 },
      { bucket: "-10 to 0", count: 5 },
      { bucket: "0 to 10", count: 12 },
      { bucket: "10 to 20", count: 4 },
      { bucket: "20+", count: 1 }
    ],
    categoryPerformance: [
      { category: "Politics", pnl: 85, count: 12 },
      { category: "Crypto", pnl: 40, count: 8 },
      { category: "Sports", pnl: 20, count: 4 }
    ],
    drawdown: Array.from({ length: 14 }, (_, i) => ({
      date: `2026-05-${14 - i}`,
      value: Math.random() * -5
    }))
  },
  bets: [
    {
      sourceTradeId: "t1",
      marketId: "m1",
      assetId: "a1",
      marketTitle: "Will Bitcoin hit $100k by June?",
      category: "Crypto",
      outcome: "YES",
      bettorTime: "2026-05-14T10:00:00Z",
      copyTime: "2026-05-14T10:01:00Z",
      delaySeconds: 60,
      bettorPrice: 0.45,
      copyPrice: 0.46,
      slippage: 0.01,
      stake: 50,
      fee: 0.50,
      sharesBought: 108.7,
      status: "open",
      currentValue: 52.1,
      copyPnl: 2.1,
      bettorNormalizedPnl: 3.2,
      copyGap: -1.1
    },
    {
      sourceTradeId: "t2",
      marketId: "m2",
      assetId: "a2",
      marketTitle: "US Presidential Election 2024",
      category: "Politics",
      outcome: "Republican",
      bettorTime: "2026-05-13T15:00:00Z",
      copyTime: "2026-05-13T15:01:00Z",
      delaySeconds: 60,
      bettorPrice: 0.52,
      copyPrice: 0.52,
      slippage: 0,
      stake: 50,
      fee: 0.50,
      sharesBought: 96.15,
      status: "won",
      payout: 96.15,
      copyPnl: 45.65,
      bettorNormalizedPnl: 46.15,
      copyGap: -0.5
    }
  ]
};
