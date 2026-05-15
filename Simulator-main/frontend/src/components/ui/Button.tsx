import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
}

export const Button = ({ 
  children, 
  className, 
  variant = 'primary', 
  size = 'md', 
  isLoading, 
  ...props 
}: ButtonProps) => {
  const variants = {
    primary: "bg-brand hover:bg-brand-light text-black dark:text-white shadow-[0_0_20px_-5px_rgba(0,71,255,0.5)]",
    secondary: "bg-surface-light hover:bg-slate-700 text-black dark:text-white",
    outline: "border border-slate-300 dark:border-slate-700 hover:border-brand text-slate-700 dark:text-slate-300 hover:text-black dark:text-white",
    danger: "bg-danger/20 hover:bg-danger text-danger hover:text-black dark:text-white border border-danger/30",
    ghost: "hover:bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:text-black dark:text-white"
  };

  const sizes = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-5 py-2.5 text-sm",
    lg: "px-8 py-3.5 text-base font-semibold"
  };

  return (
    <button 
      className={cn(
        "rounded-xl transition-all active:scale-95 disabled:opacity-50 disabled:pointer-events-none flex items-center justify-center gap-2",
        variants[variant],
        sizes[size],
        className
      )}
      disabled={isLoading || props.disabled}
      {...props}
    >
      {isLoading ? (
        <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
      ) : null}
      {children}
    </button>
  );
};
