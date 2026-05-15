export type ChartPoint = {
  date: string;
  value: number;
};

export type BettorVsCopyPoint = {
  date: string;
  bettorPnl: number;
  copyPnl: number;
};

export type SlippageImpactPoint = {
  date: string;
  sourceTradeId: string;
  bettorPrice: number;
  copyPrice: number;
  slippage: number;
};

export type DelaySensitivityPoint = {
  delaySeconds: number;
  finalPnl: number;
  copyGap: number;
};

export type CategoryPerformancePoint = {
  category: string;
  pnl: number;
  count: number;
};
