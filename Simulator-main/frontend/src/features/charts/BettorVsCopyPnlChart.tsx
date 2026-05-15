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
import type { BettorVsCopyPoint } from '../../types/chart';

interface Props {
  data: BettorVsCopyPoint[];
}

export const BettorVsCopyPnlChart = ({ data }: Props) => {
  return (
    <div className="w-full h-[300px]">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="colorBettor" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#4d82ff" stopOpacity={0.3}/>
              <stop offset="95%" stopColor="#4d82ff" stopOpacity={0}/>
            </linearGradient>
            <linearGradient id="colorCopy" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#10b981" stopOpacity={0.3}/>
              <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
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
              color: '#f8fafc'
            }}
          />
          <Legend iconType="circle" wrapperStyle={{ paddingTop: '20px' }} />
          <Area 
            type="monotone" 
            dataKey="bettorPnl" 
            name="Bettor (Normalized)" 
            stroke="#4d82ff" 
            strokeWidth={3}
            fillOpacity={1} 
            fill="url(#colorBettor)" 
            dot={false}
          />
          <Area 
            type="monotone" 
            dataKey="copyPnl" 
            name="Copy Result" 
            stroke="#10b981" 
            strokeWidth={3}
            fillOpacity={1} 
            fill="url(#colorCopy)" 
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
};
