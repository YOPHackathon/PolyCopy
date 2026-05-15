import { Link } from 'react-router-dom';

export const Header = () => {
  return (
    <header className="sticky top-0 z-50 border-b border-slate-200 dark:border-white/10 shadow-sm" style={{ backgroundColor: 'var(--header-bg)' }}>
      <div className="container mx-auto px-4 h-16 flex items-center justify-between max-w-7xl">
        <Link to="/" className="flex items-center gap-2 group">
          <div className="w-10 h-10 rounded-xl overflow-hidden flex items-center justify-center shadow-lg group-hover:scale-105 transition-transform">
            <img src="/logo.png" alt="CopyPoly Logo" className="w-full h-full object-cover" />
          </div>
          <div className="flex flex-col justify-center">
            <span className="font-bold text-xl tracking-tight leading-none text-black dark:text-white">CopyPoly</span>
          </div>
        </Link>
      </div>
    </header>
  );
};
