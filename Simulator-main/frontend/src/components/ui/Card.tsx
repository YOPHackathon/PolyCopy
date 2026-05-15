import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  hover?: boolean;
}

export const Card = ({ children, className, hover = false, ...props }: CardProps) => {
  return (
    <div 
      className={cn(
        "glass rounded-2xl p-6 overflow-visible",
        hover && "card-hover",
        className
      )} 
      {...props}
    >
      {children}
    </div>
  );
};
