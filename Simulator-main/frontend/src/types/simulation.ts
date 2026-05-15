import type { Bettor } from "./bettor";
import type { 
  ChartPoint, 
  BettorVsCopyPoint, 
  SlippageImpactPoint, 
  DelaySensitivityPoint, 
  CategoryPerformancePoint 
} from "./chart";

export type SimulationRequest = {
  bettorId?: string;
  walletAddress?: string;
  periodDays: number;
  startingBalance: number;
  amountPerBet: number;
  delaySeconds: number;
  maxSlippage?: number;
  includeFees: boolean;
};

export type SimulationSummary = {
  startingBalance: number;
  endingBalance: number;
  cashRemaining: number;
  openPositionsValue: number;
  totalPnl: number;
  realizedPnl: number;
  unrealizedPnl: number;

  bettorNormalizedPnl: number;
  copyGap: number;
  roi: number;
  bettorNormalizedRoi: number;
  roiGap: number;

  copiedBets: number;
  skippedBets: number;
  resolvedWins: number;
  resolvedLosses: number;
  openBets: number;
  winRate: number;

  totalFees: number;
  averageFee: number;
  totalSlippageCost: number;
  averageSlippage: number;
  worstSlippage: number;
  bestSlippage: number;

  maxDrawdown: number;
  dailyVolatility: number;
  perBetReturnStdDev: number;
  bestBetPnl: number;
  worstBetPnl: number;
  bestDayPnl: number;
  worstDayPnl: number;
  profitFactor: number;
  averagePnlPerBet: number;
  medianPnlPerBet: number;
};

export type SimulatedBet = {
  sourceTradeId: string;
  marketId: string;
  assetId: string;
  marketTitle: string;
  category?: string;
  outcome: string;

  bettorTime: string;
  copyTime: string;
  delaySeconds: number;

  bettorPrice: number;
  copyPrice?: number;
  slippage?: number;

  stake: number;
  fee: number;
  sharesBought?: number;

  status: "won" | "lost" | "open" | "skipped";
  payout?: number;
  currentValue?: number;

  copyPnl: number;
  bettorNormalizedPnl: number;
  copyGap: number;

  skipReason?: string;
};

export type SimulationResult = {
  simulationId: string;
  settings: SimulationRequest;
  bettor: Bettor;
  summary: SimulationSummary;
  charts: {
    realizedPnl: ChartPoint[];
    unrealizedPnl: ChartPoint[];
    portfolioValue: ChartPoint[];
    bettorVsCopyPnl: BettorVsCopyPoint[];
    slippageImpact: SlippageImpactPoint[];
    delaySensitivity: DelaySensitivityPoint[];
    pnlDistribution: { bucket: string; count: number }[];
    categoryPerformance: CategoryPerformancePoint[];
    drawdown: ChartPoint[];
  };
  bets: SimulatedBet[];
};
