import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface NumberStatProps {
  label: string;
  value: string | number;
  prefix?: string;
  suffix?: string;
  trend?: number; // percentage change or direct value change
  className?: string;
}

export const NumberStat = ({ 
  label, 
  value, 
  prefix, 
  suffix, 
  trend, 
  className
}: NumberStatProps) => {

  return (
    <div className={cn("flex flex-col", className)}>
      <span className="text-xs font-medium text-slate-500 uppercase tracking-widest mb-1">{label}</span>
      <div className="flex items-baseline gap-2">
        <span className="text-2xl font-bold text-black dark:text-white">
          {prefix}{value}{suffix}
        </span>
        {trend !== undefined && (
          <span className={cn(
            "text-xs font-semibold",
            trend > 0 ? "text-success" : trend < 0 ? "text-danger" : "text-slate-500"
          )}>
            {trend > 0 ? '+' : ''}{trend}%
          </span>
        )}
      </div>
    </div>
  );
};
