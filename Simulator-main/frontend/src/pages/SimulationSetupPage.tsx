import React, { useState } from 'react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Clock, DollarSign, ShieldCheck, Info, Loader2 } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { apiGet } from '../api/client';
import type { Bettor } from '../types/bettor';

export const SimulationSetupPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const bettorId = searchParams.get('bettorId');
  const [loading, setLoading] = useState(false);
  const [delaySeconds, setDelaySeconds] = useState<number>(10);
  const [timePeriod, setTimePeriod] = useState<string>('1w');
  const [startingBalance, setStartingBalance] = useState<number>(1000);
  const [amountPerBet, setAmountPerBet] = useState<number>(50);
  const [feePercentage, setFeePercentage] = useState<number>(0.5);

  const { data: bettor, isLoading: isBettorLoading } = useQuery<Bettor>({
    queryKey: ['bettor', bettorId],
    queryFn: () => apiGet(`/bettor/${bettorId}`),
    enabled: !!bettorId,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bettorId) return;
    setLoading(true);
    
    try {
      // Import apiPost inline if not imported at top
      const { apiPost } = await import('../api/client');
      const response = await apiPost(`/simulate/${bettorId}`, {
        time_period: timePeriod,
        delay_seconds: delaySeconds,
        starting_balance: startingBalance,
        amount_per_bet: amountPerBet,
        fee_percentage: feePercentage
      });
      
      navigate('/results', { 
        state: { 
          simulationData: response, 
          delaySeconds, 
          bettorId, 
          startingBalance,
          timePeriod,
          bettor
        } 
      });
    } catch (error) {
      console.error("Simulation failed", error);
      alert("Failed to run simulation. Check console.");
    } finally {
      setLoading(false);
    }
  };

  if (isBettorLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <Loader2 size={48} className="animate-spin text-brand" />
        <p className="text-slate-500 font-medium">Loading bettor data...</p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-in slide-in-from-bottom-8 duration-700">
      <div className="text-center space-y-2">
        <h1 className="text-4xl font-black text-black dark:text-white tracking-tighter">SIMULATION SETTINGS</h1>
        <p className="text-slate-600 dark:text-slate-400">Configure your parameters to see historical copy-trading performance.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        <div className="md:col-span-2">
          <form onSubmit={handleSubmit} className="space-y-6">
            <Card>
              <div className="space-y-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                      <Clock size={14} className="text-brand-light" />
                      Time Period
                    </label>
                    <select 
                      value={timePeriod}
                      onChange={(e) => setTimePeriod(e.target.value)}
                      className="w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-3 text-black dark:text-white focus:outline-none focus:border-brand transition-colors appearance-none"
                    >
                      <option value="1w">Last 1 Week</option>
                      <option value="1m">Last 1 Month</option>
                    </select>
                  </div>

                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                      <Clock size={14} className="text-brand-light" />
                      Copy Entry Delay
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {[{ label: '3s', value: 3 }, { label: '10s', value: 10 }, { label: '1m', value: 60 }].map((d) => (
                        <button 
                          key={d.label}
                          type="button" 
                          onClick={() => setDelaySeconds(d.value)}
                          className={`py-2 rounded-lg text-xs font-bold border transition-all ${delaySeconds === d.value ? 'bg-brand/20 border-brand text-brand-light' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-white/10 text-slate-500 hover:border-slate-600'}`}
                        >
                          {d.label}
                        </button>
                      ))}
                    </div>
                    <div className="pt-2">
                      <div className="relative">
                        <input 
                          type="number" 
                          value={delaySeconds}
                          onChange={(e) => setDelaySeconds(Math.max(0, parseInt(e.target.value) || 0))}
                          className="w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-xl pl-4 pr-24 py-3 text-black dark:text-white focus:outline-none focus:border-brand transition-colors"
                          placeholder="Custom delay..."
                          min="0"
                        />
                        <span className="absolute right-8 top-1/2 -translate-y-1/2 text-slate-500 text-xs font-bold uppercase pointer-events-none">Seconds</span>
                      </div>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                      <DollarSign size={14} className="text-brand-light" />
                      Starting Balance
                    </label>
                    <input 
                      type="number" 
                      value={startingBalance}
                      onChange={(e) => setStartingBalance(Math.max(1, parseFloat(e.target.value) || 0))}
                      className="w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-3 text-black dark:text-white focus:outline-none focus:border-brand transition-colors"
                      placeholder="e.g. 1000"
                    />
                  </div>

                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                      <DollarSign size={14} className="text-brand-light" />
                      Amount Per Bet ($)
                    </label>
                    <input 
                      type="number" 
                      step="1"
                      value={amountPerBet}
                      onChange={(e) => setAmountPerBet(Math.max(1, parseFloat(e.target.value) || 0))}
                      className="w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-3 text-black dark:text-white focus:outline-none focus:border-brand transition-colors"
                      placeholder="e.g. 50"
                    />
                    <p className="text-[10px] text-slate-500">Fixed dollar amount per copied trade (capped at remaining balance).</p>
                  </div>

                  <div className="space-y-2">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                      <ShieldCheck size={14} className="text-brand-light" />
                      Simulated Fees (%)
                    </label>
                    <input 
                      type="number" 
                      step="0.1"
                      value={feePercentage}
                      onChange={(e) => setFeePercentage(Math.max(0, parseFloat(e.target.value) || 0))}
                      className="w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-3 text-black dark:text-white focus:outline-none focus:border-brand transition-colors"
                      placeholder="e.g. 0.5"
                    />
                  </div>
                </div>

                <Button variant="primary" size="lg" className="w-full h-14" isLoading={loading} type="submit" disabled={!bettor}>
                  Run Simulation
                </Button>
              </div>
            </Card>
          </form>
        </div>

        <div className="space-y-6">
          <Card>
            <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-4">Selected Bettor</h3>
            {bettor ? (
              <>
                <div className="flex items-center gap-3 mb-6">
                  {bettor.profileImage ? (
                    <img 
                      src={bettor.profileImage} 
                      alt={bettor.username || 'Bettor'} 
                      className="w-12 h-12 rounded-full border border-brand/50 object-cover"
                    />
                  ) : (
                    <div className="w-12 h-12 rounded-full bg-gradient-to-br from-brand to-purple-600 flex items-center justify-center font-bold text-white">
                      {bettor.username?.[0]?.toUpperCase() || 'W'}
                    </div>
                  )}
                  <div className="overflow-hidden">
                    <h4 className="font-bold text-black dark:text-white truncate">
                      @{bettor.username || `${bettor.walletAddress.slice(0, 6)}...${bettor.walletAddress.slice(-4)}`}
                    </h4>
                  </div>
                </div>
                
                <div className="space-y-3">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Historical ROI</span>
                    <span className={`font-bold ${(bettor.metrics?.roi || 0) >= 0 ? 'text-success' : 'text-danger'}`}>
                      {(bettor.metrics?.roi || 0) > 0 ? '+' : ''}{(bettor.metrics?.roi || 0).toFixed(3)}%
                    </span>
                  </div>
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Win Rate</span>
                    <span className="text-black dark:text-white font-bold">{bettor.metrics?.winRate?.toFixed(3) || "0.000"}%</span>
                  </div>
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Rank</span>
                    <span className="text-brand-light font-bold">#{bettor.rank || 'N/A'}</span>
                  </div>
                </div>
              </>
            ) : (
              <div className="text-center py-4 text-slate-500 text-sm">
                No bettor selected
              </div>
            )}
          </Card>

          <div className="p-4 bg-brand/5 border border-brand/20 rounded-2xl flex gap-3">
            <Info className="text-brand-light shrink-0" size={18} />
            <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
              This simulation uses historical Polymarket data. We match the outcome shares bought by the bettor and apply your chosen delay to simulate entry price changes.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
