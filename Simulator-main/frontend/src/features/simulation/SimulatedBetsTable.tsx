import type { SimulatedBet } from '../../types/simulation';
import { Badge } from '../../components/ui/Badge';
import { ExternalLink } from 'lucide-react';

interface Props {
  bets: SimulatedBet[];
}

export const SimulatedBetsTable = ({ bets }: Props) => {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left border-separate border-spacing-y-2">
        <thead>
          <tr className="text-slate-500 text-[10px] uppercase tracking-widest">
            <th className="px-4 py-2 font-bold">Market / Outcome</th>
            <th className="px-4 py-2 font-bold">Category</th>
            <th className="px-4 py-2 font-bold text-center">Delay</th>
            <th className="px-4 py-2 font-bold">Bettor Price</th>
            <th className="px-4 py-2 font-bold">Copy Price</th>
            <th className="px-4 py-2 font-bold">PnL</th>
            <th className="px-4 py-2 font-bold">Status</th>
            <th className="px-4 py-2 font-bold text-right">Action</th>
          </tr>
        </thead>
        <tbody>
          {bets.map((bet) => (
            <tr key={bet.sourceTradeId} className="glass rounded-xl group hover:border-brand/30 transition-colors">
              <td className="px-4 py-4 rounded-l-xl">
                <div className="flex flex-col">
                  <span className="text-sm font-semibold text-black dark:text-white line-clamp-1">{bet.marketTitle}</span>
                  <span className="text-xs text-slate-600 dark:text-slate-400 font-medium">Outcome: <span className="text-brand-light">{bet.outcome}</span></span>
                </div>
              </td>
              <td className="px-4 py-4">
                <Badge variant="info">{bet.category || 'N/A'}</Badge>
              </td>
              <td className="px-4 py-4 text-center">
                <span className="text-xs font-mono text-slate-600 dark:text-slate-400">+{bet.delaySeconds}s</span>
              </td>
              <td className="px-4 py-4">
                <span className="text-sm font-semibold">${bet.bettorPrice.toFixed(3)}</span>
              </td>
              <td className="px-4 py-4">
                <div className="flex flex-col">
                  <span className="text-sm font-semibold">${bet.copyPrice?.toFixed(3)}</span>
                  {bet.slippage && bet.slippage > 0 && (
                    <span className="text-[10px] text-danger">+{ (bet.slippage * 100).toFixed(1) }% slip</span>
                  )}
                </div>
              </td>
              <td className="px-4 py-4">
                <span className={`text-sm font-bold ${bet.copyPnl >= 0 ? 'text-success' : 'text-danger'}`}>
                  {bet.copyPnl >= 0 ? '+' : ''}${bet.copyPnl.toFixed(3)}
                </span>
              </td>
              <td className="px-4 py-4">
                <Badge variant={
                  bet.status === 'won' ? 'success' : 
                  bet.status === 'lost' ? 'danger' : 
                  bet.status === 'open' ? 'warning' : 'info'
                }>
                  {bet.status}
                </Badge>
              </td>
              <td className="px-4 py-4 rounded-r-xl text-right">
                <button className="p-2 rounded-lg hover:bg-brand/20 text-slate-500 hover:text-brand-light transition-colors">
                  <ExternalLink size={16} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
