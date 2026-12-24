import { useState } from 'react'
import { motion } from 'framer-motion'
import { Sparkles, MapPin, ArrowRight, Compass, Flame, ChefHat } from 'lucide-react'

export default function Hero({ destination, setDestination, onSubmit, quickDestinations }) {
  const [isFocused, setIsFocused] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (destination.trim()) {
      onSubmit(destination.trim())
    }
  }

  return (
    <section id="planner" className="relative min-h-screen flex items-center justify-center pt-24 pb-16 px-4 sm:px-6 lg:px-8 overflow-hidden">
      {/* Cinematic Ambient Background Layer */}
      <div className="absolute inset-0 pointer-events-none">
        {/* Deep ambient photograph */}
        <motion.div 
          initial={{ scale: 1.08, opacity: 0 }}
          animate={{ scale: 1, opacity: 0.28 }}
          transition={{ duration: 1.8, ease: "easeOut" }}
          className="w-full h-full bg-cover bg-center"
          style={{
            backgroundImage: `url('https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=2000&q=85')`,
          }}
        />
        {/* Sophisticated Vignettes & Gradients */}
        <div className="absolute inset-0 bg-gradient-to-t from-[#0f0e0d] via-[#0f0e0d]/75 to-[#0f0e0d]/90" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(224,109,68,0.12)_0%,transparent_70%)]" />
      </div>

      {/* Floating Decorative Elements */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1, delay: 0.6 }}
        className="hidden xl:flex absolute top-32 right-12 z-20 items-center space-x-3 bg-white/5 backdrop-blur-md border border-white/10 px-4 py-2.5 rounded-2xl shadow-2xl"
      >
        <div className="w-8 h-8 rounded-full bg-[#e5a93c]/20 flex items-center justify-center text-[#e5a93c]">
          <ChefHat className="w-4 h-4" />
        </div>
        <div>
          <p className="text-xs font-semibold text-white">Curated Gastronomy</p>
          <p className="text-[11px] text-stone-400">Street Stalls to Michelin Counters</p>
        </div>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1, delay: 0.8 }}
        className="hidden xl:flex absolute bottom-24 left-12 z-20 items-center space-x-3 bg-white/5 backdrop-blur-md border border-white/10 px-4 py-2.5 rounded-2xl shadow-2xl"
      >
        <div className="w-8 h-8 rounded-full bg-[#e06d44]/20 flex items-center justify-center text-[#e06d44]">
          <Flame className="w-4 h-4" />
        </div>
        <div>
          <p className="text-xs font-semibold text-white">Authentic Flavors</p>
          <p className="text-[11px] text-stone-400">Zero Generic Tourist Traps</p>
        </div>
      </motion.div>

      {/* Main Content Container */}
      <div className="relative z-10 max-w-4xl mx-auto text-center flex flex-col items-center">
        
        {/* Top Tagline Pill */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="inline-flex items-center space-x-2 px-4 py-1.5 rounded-full bg-white/5 border border-white/10 backdrop-blur-sm mb-6 sm:mb-8"
        >
          <Sparkles className="w-3.5 h-3.5 text-[#e5a93c]" />
          <span className="text-xs font-medium uppercase tracking-widest text-[#e5a93c]">
            The Food Traveler's Compass
          </span>
        </motion.div>

        {/* Main Headline */}
        <motion.h1
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.1 }}
          className="font-serif text-4xl sm:text-6xl md:text-7xl font-bold tracking-tight text-white leading-[1.1] mb-6"
        >
          Travel the world, <br className="hidden sm:inline" />
          <span className="italic font-normal text-transparent bg-clip-text bg-gradient-to-r from-[#e5a93c] via-[#e06d44] to-[#f4cf8f]">
            one meal
          </span>{' '}
          at a time.
        </motion.h1>

        {/* Supporting Copy */}
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="text-base sm:text-lg md:text-xl text-stone-300 max-w-2xl font-light leading-relaxed mb-10 text-balance"
        >
          TasteTrail creates deeply personalized food journeys for travelers.
          Discover secret neighborhood dishes, iconic culinary masters, and day-by-day itineraries tailored to your unique appetite.
        </motion.p>

        {/* Destination Search & CTA Experience */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.8, delay: 0.3 }}
          className="w-full max-w-2xl"
        >
          <form
            onSubmit={handleSubmit}
            className={`relative p-2 rounded-2xl sm:rounded-full bg-[#181715]/90 backdrop-blur-2xl border transition-all duration-300 shadow-2xl ${
              isFocused
                ? 'border-[#e06d44] shadow-[#e06d44]/15 ring-2 ring-[#e06d44]/20'
                : 'border-white/15 hover:border-white/25'
            }`}
          >
            <div className="flex flex-col sm:flex-row items-center justify-between gap-2 p-1">
              {/* Input field */}
              <div className="flex items-center space-x-3 w-full px-4 py-2 sm:py-0">
                <MapPin className={`w-5 h-5 transition-colors ${isFocused ? 'text-[#e06d44]' : 'text-stone-400'}`} />
                <input
                  type="text"
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                  onFocus={() => setIsFocused(true)}
                  onBlur={() => setIsFocused(false)}
                  placeholder="Where do you want to eat? (e.g. Mumbai, Tokyo, Paris)..."
                  className="w-full bg-transparent text-white placeholder-stone-400 focus:outline-none text-sm sm:text-base font-normal tracking-wide"
                />
              </div>

              {/* Submit CTA Button */}
              <button
                type="submit"
                className="w-full sm:w-auto shrink-0 flex items-center justify-center space-x-2 px-7 py-3.5 rounded-xl sm:rounded-full bg-gradient-to-r from-[#e06d44] to-[#e5a93c] text-[#0f0e0d] font-semibold text-sm sm:text-base shadow-lg shadow-[#e06d44]/30 hover:shadow-[#e06d44]/50 hover:brightness-105 active:scale-[0.98] transition-all cursor-pointer group"
              >
                <span>Plan My Food Journey</span>
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
              </button>
            </div>
          </form>

          {/* Quick-Pick Destination Pills */}
          <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
            <span className="text-xs text-stone-400 mr-1 flex items-center gap-1 font-medium">
              <Compass className="w-3.5 h-3.5 text-stone-400" />
              Trending Destinations:
            </span>
            {quickDestinations.map((city) => (
              <button
                key={city}
                type="button"
                onClick={() => {
                  setDestination(city)
                  onSubmit(city)
                }}
                className={`text-xs px-3.5 py-1.5 rounded-full border transition-all cursor-pointer ${
                  destination.toLowerCase() === city.toLowerCase()
                    ? 'bg-[#e06d44] text-white border-[#e06d44]'
                    : 'bg-white/5 border-white/10 text-stone-300 hover:bg-white/10 hover:text-white hover:border-white/20'
                }`}
              >
                {city}
              </button>
            ))}
          </div>
        </motion.div>

        {/* Scroll Indicator */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.2, duration: 1 }}
          className="mt-16 sm:mt-20 flex flex-col items-center space-y-2 text-stone-400 text-xs tracking-widest uppercase font-medium"
        >
          <span>Scroll to explore</span>
          <motion.div
            animate={{ y: [0, 6, 0] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
            className="w-4 h-7 rounded-full border border-stone-600 flex items-start justify-center p-1"
          >
            <div className="w-1 h-1.5 bg-[#e5a93c] rounded-full" />
          </motion.div>
        </motion.div>

      </div>
    </section>
  )
}
