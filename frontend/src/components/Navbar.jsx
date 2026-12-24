import { UtensilsCrossed } from 'lucide-react'

export default function Navbar({ apiStatus, onPlanClick }) {
  return (
    <header className="fixed top-0 left-0 right-0 z-50 px-4 sm:px-8 py-4">
      <div className="max-w-7xl mx-auto backdrop-blur-xl bg-[#141312]/80 border border-white/10 rounded-full px-5 py-3 flex items-center justify-between shadow-2xl">
        {/* Brand */}
        <a href="#" className="flex items-center space-x-2.5 group">
          <div className="w-9 h-9 rounded-full bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] flex items-center justify-center text-white shadow-lg shadow-[#e06d44]/20 group-hover:scale-105 transition-transform">
            <UtensilsCrossed className="w-4 h-4" />
          </div>
          <span className="font-serif text-xl tracking-tight font-bold text-white group-hover:text-[#e5a93c] transition-colors">
            TasteTrail
          </span>
        </a>

        {/* Navigation */}
        <nav className="hidden md:flex items-center space-x-8 text-sm font-medium text-stone-300">
          <a href="#destinations" className="hover:text-white transition-colors">Destinations</a>
          <a href="#how-it-works" className="hover:text-white transition-colors">How It Works</a>
          <a href="#philosophy" className="hover:text-white transition-colors">Philosophy</a>
        </nav>

        {/* Right action & API Status */}
        <div className="flex items-center space-x-3">
          {/* Live Backend Connection Indicator */}
          <div 
            title={apiStatus.connected ? "FastAPI Backend connected" : "FastAPI Backend offline (Run: uvicorn main:app)"}
            className="hidden sm:flex items-center space-x-2 text-xs px-3 py-1.5 rounded-full bg-black/40 border border-white/5"
          >
            <span className={`w-2 h-2 rounded-full ${apiStatus.connected ? 'bg-emerald-400 animate-pulse shadow-emerald-500/50 shadow-sm' : 'bg-amber-400'}`} />
            <span className="text-stone-400 font-mono text-[11px]">
              {apiStatus.connected ? 'API Online' : 'API Offline'}
            </span>
          </div>

          <button
            onClick={onPlanClick}
            className="text-xs sm:text-sm font-semibold px-4 sm:px-5 py-2 rounded-full bg-white text-[#0f0e0d] hover:bg-[#e5a93c] hover:text-[#0f0e0d] transition-all duration-200 shadow-md hover:shadow-lg hover:shadow-[#e5a93c]/20 cursor-pointer"
          >
            Plan a Journey
          </button>
        </div>
      </div>
    </header>
  )
}
