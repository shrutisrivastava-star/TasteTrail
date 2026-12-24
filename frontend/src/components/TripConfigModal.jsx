import { motion, AnimatePresence } from 'framer-motion'
import { X, Sparkles, MapPin, Calendar, Utensils, AlertCircle, ArrowRight } from 'lucide-react'

const DURATION_OPTIONS = [
  { value: 1, label: '1 day' },
  { value: 2, label: '2 days' },
  { value: 3, label: '3 days' },
  { value: 4, label: '4 days' },
  { value: 5, label: '5 days' },
  { value: 7, label: '7 days' },
  { value: 10, label: '10 days' },
  { value: 14, label: '14 days' },
]

const DIET_OPTIONS = [
  'No preference',
  'Vegetarian',
  'Non-vegetarian',
  'Vegan',
  'Jain',
  'Halal',
]

export default function TripConfigModal({
  isOpen,
  onClose,
  destination,
  setDestination,
  days,
  setDays,
  diet,
  setDiet,
  onGenerate,
  isLoading,
  error,
}) {
  if (!isOpen) return null

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!destination.trim() || isLoading) return
    onGenerate({ destination: destination.trim(), days, diet })
  }

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-y-auto">
        {/* Backdrop */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={isLoading ? undefined : onClose}
          className="fixed inset-0 bg-black/80 backdrop-blur-md transition-opacity"
        />

        {/* Modal Window */}
        <motion.div
          initial={{ opacity: 0, scale: 0.94, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.94, y: 20 }}
          transition={{ type: 'spring', duration: 0.5, bounce: 0.15 }}
          className="relative w-full max-w-xl rounded-3xl bg-[#171513] border border-white/15 p-6 sm:p-8 shadow-2xl text-left overflow-hidden z-10"
        >
          {/* Ambient Glow */}
          <div className="absolute -top-20 -right-20 w-52 h-52 bg-[#e06d44]/20 rounded-full blur-3xl pointer-events-none" />

          {/* Close button */}
          {!isLoading && (
            <button
              type="button"
              onClick={onClose}
              className="absolute top-5 right-5 w-8 h-8 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-stone-300 hover:text-white transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          )}

          {/* Header */}
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] flex items-center justify-center text-[#0f0e0d] shadow-md shadow-[#e06d44]/20">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs uppercase tracking-widest text-[#e5a93c] font-semibold">
                Bespoke Itinerary Curator
              </p>
              <h3 className="font-serif text-2xl font-bold text-white">
                Customize Your Food Journey
              </h3>
            </div>
          </div>

          <p className="text-stone-400 text-xs sm:text-sm font-light mb-6">
            Configure your destination, duration, and dining preferences. Our AI will curate authentic local meals from breakfast to late-night bites.
          </p>

          {/* Error Message */}
          {error && (
            <div className="mb-5 p-3.5 rounded-xl bg-red-950/40 border border-red-800/60 flex items-start space-x-2.5 text-xs text-red-200">
              <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            {/* 1. Destination Input */}
            <div>
              <label className="block text-xs font-semibold text-stone-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-[#e5a93c]" />
                Destination
              </label>
              <input
                type="text"
                disabled={isLoading}
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                placeholder="e.g. Mumbai, Tokyo, Paris, Bangkok, Rome..."
                className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-white placeholder-stone-500 focus:outline-none focus:border-[#e06d44] focus:ring-1 focus:ring-[#e06d44] text-sm font-medium transition-all disabled:opacity-50"
              />
            </div>

            {/* 2. Trip Duration Pills */}
            <div>
              <label className="block text-xs font-semibold text-stone-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-[#e5a93c]" />
                Trip Duration
              </label>
              <div className="grid grid-cols-4 gap-2">
                {DURATION_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    disabled={isLoading}
                    onClick={() => setDays(opt.value)}
                    className={`py-2 px-2 text-xs font-medium rounded-xl border transition-all cursor-pointer text-center ${
                      days === opt.value
                        ? 'bg-[#e06d44] text-white border-[#e06d44] shadow-md shadow-[#e06d44]/25'
                        : 'bg-white/5 border-white/10 text-stone-300 hover:bg-white/10 hover:text-white'
                    } disabled:opacity-50`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* 3. Dietary Preference */}
            <div>
              <label className="block text-xs font-semibold text-stone-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <Utensils className="w-3.5 h-3.5 text-[#e5a93c]" />
                Dietary Preference
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {DIET_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    disabled={isLoading}
                    onClick={() => setDiet(opt)}
                    className={`py-2 px-3 text-xs font-medium rounded-xl border transition-all cursor-pointer text-center ${
                      diet === opt
                        ? 'bg-[#e5a93c] text-[#0f0e0d] font-semibold border-[#e5a93c] shadow-md shadow-[#e5a93c]/20'
                        : 'bg-white/5 border-white/10 text-stone-300 hover:bg-white/10 hover:text-white'
                    } disabled:opacity-50`}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            </div>

            {/* Submit Button */}
            <div className="pt-2">
              <button
                type="submit"
                disabled={isLoading || !destination.trim()}
                className="w-full flex items-center justify-center space-x-2 py-3.5 px-6 rounded-xl bg-gradient-to-r from-[#e06d44] to-[#e5a93c] text-[#0f0e0d] font-bold text-sm shadow-lg shadow-[#e06d44]/25 hover:shadow-[#e06d44]/40 hover:brightness-105 active:scale-[0.99] transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed group"
              >
                {isLoading ? (
                  <span className="flex items-center gap-2">
                    <span className="w-4 h-4 border-2 border-[#0f0e0d] border-t-transparent rounded-full animate-spin" />
                    Curating Culinary Journey...
                  </span>
                ) : (
                  <>
                    <span>Generate My Food Journey</span>
                    <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                  </>
                )}
              </button>
            </div>
          </form>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
