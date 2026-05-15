import { useState, useEffect, useRef } from 'react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { useNavigate } from 'react-router-dom';
import { Search, ShieldCheck, TrendingUp, Loader2, Target, AlertTriangle, Zap } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { apiGet } from '../api/client';
import type { Bettor } from '../types/bettor';

export const BettorSelectionPage = () => {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const [modalBettor, setModalBettor] = useState<Bettor | null>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    if (searchQuery.trim().length < 2) {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }

    const timer = setTimeout(async () => {
      setIsSearching(true);
      setShowDropdown(true);
      try {
        const results = await apiGet<any[]>(`/search/user?q=${encodeURIComponent(searchQuery)}`);
        setSearchResults(results);
      } catch (error) {
        console.error('Search failed:', error);
        setSearchResults([]);
      } finally {
        setIsSearching(false);
      }
    }, 400);

    return () => clearTimeout(timer);
  }, [searchQuery]);
  
  const { data: verifiedBettors, isLoading } = useQuery<Bettor[]>({
    queryKey: ['verifiedBettors'],
    queryFn: () => apiGet<Bettor[]>('/verified-bettors'),
  });

  const copyableBadgeColor = (status?: string) => {
    switch (status) {
      case 'YES': return 'success';
      case 'CONDITIONAL': return 'warning';
      case 'DEPENDS': return 'info';
      default: return 'info';
    }
  };

  return (
    <div className="space-y-12 animate-in fade-in duration-1000">
      <div className="flex flex-col items-center text-center space-y-4 pt-4">
        <h1 className="text-4xl md:text-5xl font-black text-black dark:text-white tracking-tighter max-w-3xl leading-tight">
          WHO SHOULD YOU <span className="text-brand">COPY?</span>
        </h1>
        <p className="text-lg text-slate-600 dark:text-slate-400 max-w-xl">
          Choose a top performing Polymarket trader to simulate his trading
        </p>

        <div className="w-full max-w-2xl relative group" ref={dropdownRef}>
          <div className="absolute -inset-1 bg-gradient-to-r from-brand to-purple-600 rounded-2xl blur opacity-25 group-hover:opacity-50 transition duration-1000"></div>
          <div className="relative flex items-center bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-2xl p-2 pl-6">
            <Search className="text-slate-500" size={20} />
            <input 
              type="text" 
              placeholder="Search username" 
              className="flex-1 bg-transparent border-none focus:ring-0 text-black dark:text-white px-4 py-3 placeholder:text-slate-600 dark:text-slate-400"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onFocus={() => searchQuery.length >= 2 && setShowDropdown(true)}
            />
            <Button size="lg" disabled={isSearching}>
              {isSearching ? <Loader2 size={20} className="animate-spin" /> : 'Search'}
            </Button>
          </div>

          {showDropdown && (
            <div className="absolute top-full left-0 right-0 mt-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-white/10 rounded-2xl shadow-2xl overflow-hidden z-50 animate-in slide-in-from-top-2 duration-200">
              {isSearching ? (
                <div className="p-8 text-center">
                  <Loader2 size={32} className="animate-spin text-brand mx-auto mb-2" />
                  <p className="text-sm text-slate-500">Searching Polymarket...</p>
                </div>
              ) : searchResults.length > 0 ? (
                <div className="max-h-[400px] overflow-y-auto">
                  {searchResults.map((user) => (
                    <button
                      key={user.wallet_id}
                      onClick={() => navigate(`/profile/${user.wallet_id}`)}
                      className="w-full p-4 flex items-center justify-between hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors border-b border-slate-100 dark:border-white/5 last:border-0"
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-brand/10 flex items-center justify-center font-bold text-brand-light">
                          {user.username?.[0] || 'W'}
                        </div>
                        <div className="text-left">
                          <p className="font-bold text-black dark:text-white">@{user.username || 'Anonymous'}</p>
                          <p className="text-[10px] text-slate-500 truncate w-32 sm:w-48 font-mono">{user.wallet_id}</p>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              ) : searchQuery.length >= 2 ? (
                <div className="p-8 text-center text-slate-500">
                  <p>No bettors found matching "{searchQuery}"</p>
                </div>
              ) : null}
            </div>
          )}
        </div>
      </div>

      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold flex items-center gap-3">
            <ShieldCheck className="text-success" size={24} />
            Verified Bettors
          </h2>
          <div className="flex items-center gap-4 text-xs font-bold text-slate-500 uppercase tracking-widest">
            <span className="flex items-center gap-1.5"><Target size={14} /> AI Verified</span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {isLoading ? (
            Array(3).fill(0).map((_, i) => (
              <Card key={i} className="h-[500px] animate-pulse bg-slate-100 dark:bg-slate-800/50 border-slate-200 dark:border-white/5">
                <div className="h-full w-full" />
              </Card>
            ))
          ) : verifiedBettors && verifiedBettors.length > 0 ? (
            verifiedBettors.map((bettor) => (
            <Card key={bettor.id} hover className="flex flex-col h-full border-2 border-success/50 bg-slate-50 dark:bg-slate-900 shadow-md font-medium">
              {/* Header: Avatar + Name + Rank */}
              <div className="flex justify-between items-start mb-4">
                <div className="flex items-center gap-3">
                  
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-bold text-lg text-black dark:text-white truncate max-w-[150px]">
                        @{bettor.username || `${bettor.walletAddress.slice(0, 6)}...${bettor.walletAddress.slice(-4)}`}
                      </h3>
                      <div className="flex flex-wrap gap-1">
                        <Badge variant={copyableBadgeColor(bettor.copyable)} className="whitespace-nowrap flex items-center">
                          <ShieldCheck size={10} className="mr-1" />
                          {bettor.copyable}
                        </Badge>
                        {bettor.sectorsToFollow?.map((sector) => (
                          <Badge key={sector} variant="success" className="whitespace-nowrap">{sector}</Badge>
                        ))}
                        {bettor.sectorsToIgnore?.map((sector) => (
                          <Badge key={sector} variant="danger" className="whitespace-nowrap flex items-center">
                            <AlertTriangle size={8} className="mr-1" />
                            Avoid: {sector}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
                <div className="flex flex-col items-end shrink-0">
                  <span className="text-[10px] font-bold text-slate-500 uppercase">Rank</span>
                  <span className="text-lg font-black text-black dark:text-white">#{bettor.rank}</span>
                </div>
              </div>

              {/* PnL */}
              <div className="flex flex-col mb-4 bg-slate-50/80 dark:bg-slate-900/50 p-4 rounded-xl border border-slate-200 dark:border-white/10">
                <span className="text-xs text-slate-600 dark:text-slate-400 font-medium mb-1">Total Profit (Realized PNL)</span>
                <span className={`text-3xl font-black ${bettor.metrics?.realizedPnl && bettor.metrics.realizedPnl > 10000 ? 'text-success' : 'text-black dark:text-white'}`}>
                  ${(bettor.metrics?.realizedPnl || 0).toLocaleString()}
                </span>
              </div>

              {/* Metrics Grid */}
              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="flex flex-col p-3 bg-slate-100 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-white/10">
                  <span className="text-[10px] text-slate-600 dark:text-slate-400 uppercase font-bold tracking-widest">Est. ROI</span>
                  <span className={`text-lg font-bold ${(bettor.metrics?.roi || 0) >= 0 ? 'text-success' : 'text-danger'}`}>
                    {(bettor.metrics?.roi || 0) > 0 ? '+' : ''}{(bettor.metrics?.roi || 0).toFixed(1)}%
                  </span>
                </div>
                <div className="flex flex-col p-3 bg-slate-100 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-white/10">
                  <span className="text-[10px] text-slate-600 dark:text-slate-400 uppercase font-bold tracking-widest">Win Rate</span>
                  <span className="text-lg font-bold text-black dark:text-white">{(bettor.metrics?.winRate || 0).toFixed(1)}%</span>
                </div>
              </div>

              {/* Scores */}
              {bettor.scores && (
                <div className="grid grid-cols-2 gap-2 mb-4">
                  {bettor.scores.edgeQuality != null && (
                    <div className="flex items-center gap-2 p-2 bg-slate-100 dark:bg-slate-800 rounded-lg">
                      <Zap size={12} className="text-warning" />
                      <span className="text-[10px] text-slate-500 uppercase font-bold">Edge</span>
                      <span className="text-sm font-black text-black dark:text-white ml-auto">{bettor.scores.edgeQuality}/10</span>
                    </div>
                  )}
                  {bettor.scores.copyViability != null && (
                    <div className="flex items-center gap-2 p-2 bg-slate-100 dark:bg-slate-800 rounded-lg">
                      <Target size={12} className="text-brand-light" />
                      <span className="text-[10px] text-slate-500 uppercase font-bold">Copy</span>
                      <span className="text-sm font-black text-black dark:text-white ml-auto">{bettor.scores.copyViability}/10</span>
                    </div>
                  )}
                  {bettor.scores.consistency != null && (
                    <div className="flex items-center gap-2 p-2 bg-slate-100 dark:bg-slate-800 rounded-lg">
                      <ShieldCheck size={12} className="text-success" />
                      <span className="text-[10px] text-slate-500 uppercase font-bold">Consist.</span>
                      <span className="text-sm font-black text-black dark:text-white ml-auto">{bettor.scores.consistency}/10</span>
                    </div>
                  )}
                  {bettor.scores.skillVsFluke != null && (
                    <div className="flex items-center gap-2 p-2 bg-slate-100 dark:bg-slate-800 rounded-lg">
                      <TrendingUp size={12} className="text-info" />
                      <span className="text-[10px] text-slate-500 uppercase font-bold">Skill</span>
                      <span className="text-sm font-black text-black dark:text-white ml-auto">{bettor.scores.skillVsFluke}/10</span>
                    </div>
                  )}
                </div>
              )}

              {/* Why Copy - Recommendation with Modal trigger */}
              {bettor.recommendation && (
                <div 
                  className="mb-4 p-3 bg-success/5 border border-success/20 rounded-xl cursor-pointer transition-all hover:bg-success/10 hover:border-success/40 group/why"
                  onClick={(e) => {
                    e.stopPropagation();
                    setModalBettor(bettor);
                  }}
                >
                  <p className="text-[10px] font-bold text-success uppercase tracking-widest mb-1">Why Copy?</p>
                  <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed line-clamp-3">
                    {bettor.recommendation}
                  </p>
                  <div className="mt-2 flex items-center text-[10px] text-success font-bold opacity-0 group-hover/why:opacity-100 transition-opacity">
                    <span>Read Full AI Verdict</span>
                    <TrendingUp size={10} className="ml-1" />
                  </div>
                </div>
              )}

              {/* Conditions Preview (Static) */}
              {bettor.conditions && bettor.conditions.length > 0 && (
                <div className="mb-4">
                  <p className="text-[10px] font-bold text-warning uppercase tracking-widest mb-2">Conditions Preview</p>
                  <ul className="space-y-1">
                    {bettor.conditions.slice(0, 2).map((condition, i) => (
                      <li key={i} className="text-[11px] text-slate-500 flex items-start gap-1.5">
                        <AlertTriangle size={10} className="text-warning shrink-0 mt-0.5" />
                        <span className="line-clamp-1">{condition}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* CTA */}
              <div className="mt-auto">
                <Button 
                  variant="primary" 
                  className="w-full font-bold group"
                  onClick={() => navigate(`/profile/${bettor.id}`)}
                >
                  View Profile
                  <TrendingUp size={16} className="group-hover:translate-x-1 group-hover:-translate-y-1 transition-transform" />
                </Button>
              </div>
            </Card>
            ))
          ) : (
            <div className="col-span-full flex flex-col items-center justify-center py-16 text-center">
              <ShieldCheck size={48} className="text-slate-300 dark:text-slate-600 mb-4" />
              <h3 className="text-lg font-bold text-slate-500 mb-2">No Verified Bettors Yet</h3>
              <p className="text-sm text-slate-400 max-w-md">
                Our AI is analyzing wallets for copyability. Verified bettors will appear here once they pass the evaluation pipeline.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Modal */}
      {modalBettor && (
        <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 sm:p-6">
          <div 
            className="absolute inset-0 bg-slate-900/60 backdrop-blur-sm animate-in fade-in duration-300"
            onClick={() => setModalBettor(null)}
          />
          <div className="relative w-full max-w-2xl bg-white dark:bg-slate-900 rounded-3xl shadow-2xl border border-slate-200 dark:border-white/10 overflow-hidden animate-in zoom-in-95 duration-300">
            <div className="p-8 space-y-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="p-3 bg-success/10 rounded-2xl">
                    <ShieldCheck className="text-success" size={28} />
                  </div>
                  <div>
                    <h3 className="text-xl font-black text-black dark:text-white leading-none">AI Verification Report</h3>
                    <p className="text-sm text-slate-500 font-medium mt-1">@{modalBettor.username || modalBettor.walletAddress.slice(0, 10)}</p>
                  </div>
                </div>
                <button 
                  onClick={() => setModalBettor(null)}
                  className="p-2 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
                >
                  <Search className="rotate-45 text-slate-400" size={24} />
                </button>
              </div>

              <div className="space-y-4">
                <div className="p-4 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-100 dark:border-white/5">
                  <div className="flex items-center gap-2 mb-3">
                    <Zap size={14} className="text-success" />
                    <p className="text-[10px] font-bold text-success uppercase tracking-widest">Full AI Recommendation</p>
                  </div>
                  <p className="text-base text-slate-600 dark:text-slate-200 leading-relaxed font-medium italic">
                    "{modalBettor.recommendation}"
                  </p>
                </div>
              </div>

              <div className="pt-6 border-t border-slate-100 dark:border-white/5 flex justify-end">
                <Button variant="primary" onClick={() => setModalBettor(null)} className="font-bold px-8">
                  Got it
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
