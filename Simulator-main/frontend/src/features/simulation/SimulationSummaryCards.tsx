import type { SimulationSummary } from '../../types/simulation';
import { Card } from '../../components/ui/Card';
import { NumberStat } from '../../components/ui/NumberStat';
import { TrendingUp, TrendingDown, Target, Zap, AlertTriangle } from 'lucide-react';

interface Props {
  summary: SimulationSummary;
}

export const SimulationSummaryCards = ({ summary }: Props) => {
  const cards = [
    {
      label: 'Total PnL',
      value: summary.totalPnl.toFixed(3),
      prefix: '$',
      trend: summary.roi,
      icon: summary.totalPnl >= 0 ? TrendingUp : TrendingDown,
      iconColor: summary.totalPnl >= 0 ? 'text-success' : 'text-danger'
    },
    {
      label: 'Win Rate',
      value: summary.winRate.toFixed(3),
      suffix: '%',
      icon: Target,
      iconColor: 'text-brand-light'
    },
    {
      label: 'Copy Gap',
      value: summary.copyGap.toFixed(3),
      prefix: '$',
      type: summary.copyGap >= 0 ? 'positive' : 'negative' as any,
      icon: AlertTriangle,
      iconColor: summary.copyGap >= 0 ? 'text-success' : 'text-warning'
    },
    {
      label: 'Total Fees',
      value: summary.totalFees.toFixed(3),
      prefix: '$',
      icon: Zap,
      iconColor: 'text-slate-500'
    }
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((card, i) => {
        const Icon = card.icon;
        return (
          <Card key={i} className="flex items-center justify-between">
            <NumberStat 
              label={card.label} 
              value={card.value} 
              prefix={card.prefix} 
              suffix={card.suffix}
              trend={card.trend}
            />
            <div className={`p-3 rounded-xl bg-slate-100 dark:bg-slate-800 ${card.iconColor}`}>
              <Icon size={24} />
            </div>
          </Card>
        );
      })}
    </div>
  );
};
