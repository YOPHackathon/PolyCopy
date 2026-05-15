import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { NumberStat } from '../components/ui/NumberStat';
import { useNavigate, useParams, Link } from 'react-router-dom';
import { ArrowLeft, TrendingUp, Activity, Loader2, AlertCircle } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { apiGet } from '../api/client';
import type { Bettor } from '../types/bettor';

interface Trade {
  title: string;
  side: string;
  amount: number;
  price: number;
}

export const BettorProfilePage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  
  const { data: bettor, isLoading: isBettorLoading, error: bettorError } = useQuery<Bettor>({
    queryKey: ['bettor', id],
    queryFn: () => apiGet(`/bettor/${id}`),
    enabled: !!id,
  });

  const { data: trades, isLoading: isTradesLoading } = useQuery<Trade[]>({
    queryKey: ['trades', id],
    queryFn: () => apiGet(`/trades/${id}?limit=5`),
    enabled: !!id,
  });

  const isLoading = isBettorLoading || isTradesLoading;

  if (bettorError) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <AlertCircle size={48} className="text-red-500" />
        <h2 className="text-2xl font-bold">Error loading profile</h2>
        <p className="text-slate-500">Could not find data for this wallet address.</p>
        <Button onClick={() => navigate('/')}>Return to Leaderboard</Button>
      </div>
    );
  }

  if (isLoading || !bettor) {
    return (
      <div className="space-y-8 animate-in fade-in duration-700 max-w-5xl mx-auto">
        <div>
          <div className="h-4 w-32 bg-slate-200 dark:bg-slate-800 rounded animate-pulse mb-4" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <Card className="md:col-span-1 space-y-6">
            <div className="flex flex-col items-center text-center space-y-4">
              <div className="w-24 h-24 rounded-full bg-slate-200 dark:bg-slate-800 animate-pulse" />
              <div className="h-8 w-40 bg-slate-200 dark:bg-slate-800 rounded animate-pulse" />
              <div className="h-6 w-20 bg-slate-200 dark:bg-slate-800 rounded animate-pulse" />
            </div>
            <div className="pt-4 border-t border-slate-200 dark:border-white/10 space-y-4">
              <div className="h-4 w-24 bg-slate-200 dark:bg-slate-800 rounded animate-pulse" />
              <div className="flex gap-2">
                <div className="h-6 w-16 bg-slate-200 dark:bg-slate-800 rounded animate-pulse" />
                <div className="h-6 w-16 bg-slate-200 dark:bg-slate-800 rounded animate-pulse" />
              </div>
            </div>
          </Card>

          <div className="md:col-span-2 space-y-8">
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {[1, 2, 3].map((i) => (
                <Card key={i} className="h-32 bg-slate-100 dark:bg-slate-900/50 animate-pulse">
                  <div />
                </Card>
              ))}
            </div>
            <Card className="h-64 bg-slate-100 dark:bg-slate-900/50 animate-pulse">
              <div />
            </Card>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-700 max-w-5xl mx-auto">
      <div>
        <Link to="/" className="text-slate-500 hover:text-black dark:text-white flex items-center gap-2 text-sm mb-4 transition-colors w-fit">
          <ArrowLeft size={16} />
          Back to Leaderboard
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        {/* Profile Sidebar */}
        <Card className="md:col-span-1 space-y-6">
          <div className="flex flex-col items-center text-center space-y-4">
            {bettor.profileImage ? (
              <img 
                src={bettor.profileImage} 
                alt={bettor.username || 'Bettor'} 
                className="w-24 h-24 rounded-full border border-brand/50 shadow-[0_0_30px_-5px_rgba(0,71,255,0.3)] object-cover"
              />
            ) : bettor.username ? (
              <div className="w-24 h-24 rounded-full bg-gradient-to-br from-brand/20 to-purple-600/20 border border-brand/50 flex items-center justify-center font-bold text-brand-light text-4xl shadow-[0_0_30px_-5px_rgba(0,71,255,0.3)]">
                {bettor.username[0].toUpperCase()}
              </div>
            ) : (
              <div className="w-24 h-24 rounded-full bg-slate-200 dark:bg-slate-800 flex items-center justify-center">
                <Loader2 className="animate-spin text-slate-400" size={32} />
              </div>
            )}
            <div>
              <h1 className="text-2xl font-black text-black dark:text-white">
                @{bettor.username || `${bettor.walletAddress.slice(0, 6)}...${bettor.walletAddress.slice(-4)}`}
              </h1>
            </div>
            {bettor.rank && <Badge variant="brand" className="px-4 py-1 text-xs">Rank #{bettor.rank}</Badge>}
          </div>

          <div className="pt-4 border-t border-slate-200 dark:border-white/10 space-y-4">
            <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest">Categories</h3>
            <div className="flex flex-wrap gap-2">
              {bettor.tags && bettor.tags.length > 0 ? (
                bettor.tags.map((tag) => (
                  <Badge key={tag.name} variant="info">{tag.name}</Badge>
                ))
              ) : (
                <span className="text-xs text-slate-400 italic">No specific categories</span>
              )}
            </div>
          </div>

          <div className="pt-4 mt-auto">
            <Button 
              variant="primary" 
              size="lg"
              className="w-full font-bold group"
              onClick={() => navigate(`/setup?bettorId=${bettor.id}`)}
            >
              Simulate this bettor
              <TrendingUp size={16} className="group-hover:translate-x-1 group-hover:-translate-y-1 transition-transform" />
            </Button>
          </div>
        </Card>

        {/* Main Content */}
        <div className="md:col-span-2 space-y-8">
          {/* Metrics Grid */}
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <Card className="flex flex-col items-center text-center justify-center py-6">
              <NumberStat 
                label="Realized PnL" 
                value={bettor.metrics?.realizedPnl?.toFixed(3) || "0.000"} 
                prefix="$" 
                className="items-center"
              />
            </Card>
            <Card className="flex flex-col items-center text-center justify-center py-6">
              <NumberStat 
                label="Win Rate" 
                value={bettor.metrics?.winRate?.toFixed(3) || "0.000"} 
                suffix="%" 
                className="items-center"
              />
            </Card>
            <Card className="flex flex-col items-center text-center justify-center py-6 col-span-2 md:col-span-1">
              <NumberStat 
                label="Historical ROI" 
                value={bettor.metrics?.roi?.toFixed(3) || "0.000"} 
                suffix="%" 
                className="items-center"
              />
            </Card>
          </div>

          {/* Recent Bets Preview */}
          <Card>
            <div className="mb-6">
              <h3 className="font-bold text-lg flex items-center gap-2">
                <Activity className="text-brand-light" size={20} />
                Recent Trades
              </h3>
            </div>
            
            <div className="space-y-3">
              {trades && trades.length > 0 ? (
                trades.map((trade, i) => (
                  <div key={i} className="flex flex-col sm:flex-row sm:items-center justify-between p-4 rounded-xl bg-slate-50/80 dark:bg-slate-900/50 border border-slate-200 dark:border-white/10 hover:border-brand/30 transition-colors gap-4">
                    <div>
                      <h4 className="text-sm font-semibold text-black dark:text-white line-clamp-1">{trade.title}</h4>
                      <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                        {trade.side} <span className="text-brand-light font-bold">YES</span> @ ${trade.price.toFixed(3)}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-[10px] text-slate-500 uppercase font-bold tracking-widest">Position Size</p>
                      <p className="text-sm font-bold text-black dark:text-white">${trade.amount.toLocaleString()}</p>
                    </div>
                  </div>
                ))
              ) : (
                <div className="text-center py-8 text-slate-500 italic">No recent trades found</div>
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};
