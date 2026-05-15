import React from 'react';
import { Header } from './Header';

interface AppShellProps {
  children: React.ReactNode;
}

export const AppShell = ({ children }: AppShellProps) => {
  return (
    <div className="min-h-screen flex flex-col">
      <Header />
      <main className="flex-1 container mx-auto px-4 py-8 max-w-7xl">
        {children}
      </main>
      <footer className="py-8 border-t border-slate-200 dark:border-white/10/50 text-center text-slate-500 text-sm">
        <p>&copy; 2026 CopyPoly</p>
      </footer>
    </div>
  );
};
