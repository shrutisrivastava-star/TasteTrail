import { UtensilsCrossed } from 'lucide-react'

export default function Footer({ apiStatus }) {
  return (
    <footer className="border-t border-white/10 bg-[#0b0a09] text-stone-400 py-16 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-8">
        {/* Brand column */}
        <div className="flex flex-col items-center md:items-start text-center md:text-left space-y-3">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] flex items-center justify-center text-white">
              <UtensilsCrossed className="w-4 h-4" />
            </div>
            <span className="font-serif text-xl font-bold text-white tracking-tight">
              TasteTrail
            </span>
          </div>
          <p className="text-xs sm:text-sm text-stone-400 max-w-sm font-light">
            Curating deep culinary explorations across the world&apos;s greatest food capitals. Travel the world, one meal at a time.
          </p>
        </div>

        {/* Links */}
        <div className="flex flex-wrap justify-center gap-6 sm:gap-10 text-xs sm:text-sm font-medium">
          <a href="#destinations" className="hover:text-white transition-colors">Featured Cities</a>
          <a href="#how-it-works" className="hover:text-white transition-colors">How It Works</a>
          <a href="#planner" className="hover:text-white transition-colors">Food Journey Planner</a>
          <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer" className="hover:text-white transition-colors">FastAPI Docs</a>
        </div>

        {/* Backend health status badge */}
        <div className="flex flex-col items-center md:items-end space-y-1.5 text-xs">
          <div className="flex items-center space-x-2 px-3 py-1.5 rounded-full bg-white/5 border border-white/10">
            <span className={`w-2 h-2 rounded-full ${apiStatus.connected ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`} />
            <span className="text-stone-300 font-mono text-[11px]">
              FastAPI: {apiStatus.connected ? 'Connected (200 OK)' : 'Offline / Standby'}
            </span>
          </div>
          <p className="text-[11px] text-stone-400">Phase 2 • Foundation & Motion</p>
        </div>
      </div>

      <div className="max-w-7xl mx-auto mt-12 pt-6 border-t border-white/5 flex flex-col sm:flex-row items-center justify-between text-xs text-stone-400 gap-4">
        <p>© {new Date().getFullYear()} TasteTrail. All rights reserved.</p>
        <p className="flex items-center gap-1">
          Designed with intentional craft for epicures & travelers.
        </p>
      </div>
    </footer>
  )
}
