export type BettorScores = {
  consistency?: number;
  edgeQuality?: number;
  copyViability?: number;
  skillVsFluke?: number;
};

export type Bettor = {
  id: string;
  username?: string;
  walletAddress: string;
  profileImage?: string;
  rank?: number;
  tags?: { name: string; weight?: number }[];
  metrics?: {
    realizedPnl?: number;
    unrealizedPnl?: number;
    roi?: number;
    winRate?: number;
    volume?: number;
    amountOfBets?: number;
  };
  copyable?: string;
  sectorsToFollow?: string[];
  sectorsToIgnore?: string[];
  traderProfile?: string;
  recommendation?: string;
  conditions?: string[];
  scores?: BettorScores;
};
