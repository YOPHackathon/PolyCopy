import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { ArrowLeft, RefreshCw } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Area,
  AreaChart
} from 'recharts';

export const SimulationResultsPage = () => {
  const location = useLocation();
  const navigate = useNavigate();

  // Destructure the state passed from SimulationSetupPage
  const state = location.state as any;
  if (!state || !state.simulationData) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <p className="text-slate-500 font-medium">No simulation data found.</p>
        <Button variant="primary" onClick={() => navigate('/setup')}>Go Back to Setup</Button>
      </div>
    );
  }

  const { simulationData, timePeriod, bettor } = state;

  return (
    <div className="space-y-8 animate-in fade-in duration-700">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <Link to={`/setup?bettorId=${bettor?.walletAddress || ''}`} className="text-slate-500 hover:text-black dark:text-white flex items-center gap-2 text-sm mb-2 transition-colors">
            <ArrowLeft size={16} />
            Back to settings
          </Link>
          <h1 className="text-3xl font-bold text-black dark:text-white tracking-tight">Simulation Results</h1>
          <p className="text-slate-600 dark:text-slate-400">
            Copying <span className="text-brand-light font-bold">@{bettor?.username || 'Bettor'}</span> over the last <span className="text-black dark:text-white font-semibold">{timePeriod === '1w' ? '1 Week' : '1 Month'}</span>
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Button variant="primary" size="sm" onClick={() => navigate(`/setup?bettorId=${bettor?.walletAddress || ''}`)}>
            <RefreshCw size={16} />
            Re-run
          </Button>
        </div>
      </div>

      {/* Top Metrics Bar */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
        <Card>
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Total PnL</h3>
          <div className={`text-3xl font-black ${simulationData.total_pnl >= 0 ? 'text-success' : 'text-danger'}`}>
            {simulationData.total_pnl >= 0 ? '+' : '-'}${Math.abs(simulationData.total_pnl).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        </Card>
        <Card>
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Win Rate</h3>
          <div className="text-3xl font-black text-black dark:text-white">
            {simulationData.win_rate.toFixed(1)}%
          </div>
          <p className="text-[10px] text-slate-500 mt-1">{simulationData.resolved_trades || 0} resolved trades</p>
        </Card>
        <Card>
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Copy Gap (Avg Slippage)</h3>
          <div className="text-3xl font-black text-warning">
            {simulationData.copy_gap.toFixed(4)}%
          </div>
        </Card>
        <Card>
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Trade Breakdown</h3>
          <div className="text-3xl font-black text-black dark:text-white">
            {simulationData.total_trades || simulationData.trades?.length || 0}
          </div>
          <div className="flex gap-2 mt-1 flex-wrap">
            {simulationData.open_trades > 0 && <span className="text-[10px] text-yellow-400">{simulationData.open_trades} open</span>}
            {simulationData.skipped_trades > 0 && <span className="text-[10px] text-slate-500">{simulationData.skipped_trades} skipped</span>}
          </div>
        </Card>
      </div>

      {/* Performance Graph */}
      <Card>
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="font-bold text-lg">PnL Performance Over Time</h3>
            <p className="text-xs text-slate-500 uppercase tracking-widest font-semibold">Bettor vs Copier Comparison</p>
          </div>
        </div>
        <div className="w-full h-[400px]">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={simulationData.graph_data}>
              <defs>
                <linearGradient id="colorBettor" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#4d82ff" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#4d82ff" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="colorCopy" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis
                dataKey="date"
                stroke="#64748b"
                fontSize={12}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                stroke="#64748b"
                fontSize={12}
                tickLine={false}
                axisLine={false}
                tickFormatter={(value) => `$${value}`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '12px',
                  color: '#000000'
                }}
              />
              <Legend iconType="circle" wrapperStyle={{ paddingTop: '20px' }} />
              <Area
                type="monotone"
                dataKey="bettor_pnl"
                name="Bettor PnL (Scaled)"
                stroke="#4d82ff"
                strokeWidth={3}
                fillOpacity={1}
                fill="url(#colorBettor)"
                dot={false}
              />
              <Area
                type="monotone"
                dataKey="copy_pnl"
                name="Simulated Copy PnL"
                stroke="#10b981"
                strokeWidth={3}
                fillOpacity={1}
                fill="url(#colorCopy)"
                dot={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Slippage Table */}
      <Card>
        <h3 className="font-bold text-lg mb-2">Recent Slippage per Trade</h3>
        <p className="text-xs text-slate-500 uppercase tracking-widest font-semibold mb-6">Original Price vs Simulated Filled Price</p>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs font-bold text-slate-500 uppercase tracking-widest border-b border-slate-200 dark:border-white/10">
              <tr>
                <th className="pb-4 font-bold">Bet</th>
                <th className="pb-4 font-bold text-center">Original Price</th>
                <th className="pb-4 font-bold text-center">Simulated Price</th>
                <th className="pb-4 font-bold text-center">Slippage %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/5">
              {simulationData.slippage_table.map((trade: any, idx: number) => (
                <tr key={idx} className="group">
                  <td className="py-4">
                    <div className="font-bold text-black dark:text-white truncate max-w-[300px]">
                      {trade.title}
                    </div>
                  </td>
                  <td className="py-4 font-mono text-center">${trade.original_price.toFixed(4)}</td>
                  <td className="py-4 font-mono text-warning text-center">${trade.simulated_price.toFixed(4)}</td>
                  <td className="py-4 font-mono text-center text-danger">+{trade.slippage_percent.toFixed(2)}%</td>
                </tr>
              ))}
              {simulationData.slippage_table.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-8 text-center text-slate-500">No trades recorded</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Simulated Bets Log */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold">Simulated Bets Log</h2>
          <span className="text-xs font-bold text-slate-500 uppercase bg-slate-100 dark:bg-slate-800 px-3 py-1 rounded-full">
            Total: {simulationData.trades.length} Trades
          </span>
        </div>

        <Card className="!p-0 overflow-hidden border border-slate-200 dark:border-white/10">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-900/50 text-xs font-bold text-slate-500 uppercase tracking-widest border-b border-slate-200 dark:border-white/10">
                <tr>
                  <th className="py-4 px-6 font-bold">Date & Market</th>
                  <th className="py-4 px-6 font-bold">Side</th>
                  <th className="py-4 px-6 font-bold">Simulated Size</th>
                  <th className="py-4 px-6 font-bold">Filled Price</th>
                  <th className="py-4 px-6 font-bold">Outcome</th>
                  <th className="py-4 px-6 font-bold text-right">PnL</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/5 bg-white dark:bg-transparent">
                {simulationData.trades.map((bet: any, idx: number) => (
                  <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-white/5 transition-colors group">
                    <td className="py-4 px-6">
                      <div className="font-bold text-black dark:text-white truncate max-w-[250px]">{bet.title}</div>
                      <div className="text-xs text-slate-500 mt-1">{bet.date}</div>
                    </td>
                    <td className="py-4 px-6">
                      <span className={`px-2 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider ${bet.side === 'BUY' ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'
                        }`}>
                        {bet.side}
                      </span>
                    </td>
                    <td className="py-4 px-6 font-mono">${bet.copier_size.toFixed(2)}</td>
                    <td className="py-4 px-6 font-mono">${bet.simulated_price.toFixed(4)}</td>
                    <td className="py-4 px-6">
                      <span className={`px-2 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider ${bet.status === 'won' ? 'bg-success/10 text-success' : bet.status === 'lost' ? 'bg-danger/10 text-danger' : 'bg-yellow-500/10 text-yellow-400'
                        }`}>
                        {bet.status === 'won' ? 'WON' : bet.status === 'lost' ? 'LOST' : 'OPEN'}
                      </span>
                    </td>
                    <td className="py-4 px-6 text-right">
                      <div className={`font-mono font-bold ${bet.pnl >= 0 ? 'text-success' : 'text-danger'}`}>
                        {bet.pnl >= 0 ? '+' : '-'}${Math.abs(bet.pnl).toFixed(2)}
                      </div>
                    </td>
                  </tr>
                ))}
                {simulationData.trades.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-12 text-center text-slate-500">
                      No bets simulated for this period
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
};
