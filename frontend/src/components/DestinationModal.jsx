import { motion, AnimatePresence } from 'framer-motion'
import { X, Sparkles, Clock, Info } from 'lucide-react'

export default function DestinationModal({ isOpen, onClose, destination }) {
  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-y-auto">
        {/* Backdrop */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 bg-black/80 backdrop-blur-md transition-opacity"
        />

        {/* Modal Card */}
        <motion.div
          initial={{ opacity: 0, scale: 0.94, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.94, y: 20 }}
          transition={{ type: 'spring', duration: 0.5, bounce: 0.15 }}
          className="relative w-full max-w-lg rounded-3xl bg-[#171513] border border-white/15 p-6 sm:p-8 shadow-2xl text-left overflow-hidden z-10"
        >
          {/* Subtle Ambient Header Glow */}
          <div className="absolute -top-16 -right-16 w-48 h-48 bg-[#e06d44]/20 rounded-full blur-2xl pointer-events-none" />

          {/* Close button */}
          <button
            onClick={onClose}
            className="absolute top-5 right-5 w-8 h-8 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-stone-300 hover:text-white transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>

          {/* Icon Badge */}
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] flex items-center justify-center text-[#0f0e0d] mb-5 shadow-lg shadow-[#e06d44]/20">
            <Sparkles className="w-6 h-6" />
          </div>

          {/* Primary Phase 2 Confirmation Response */}
          <p className="text-xs uppercase tracking-widest text-[#e5a93c] font-semibold mb-2">
            Food Journey Confirmed
          </p>
          <h3 className="font-serif text-2xl sm:text-3xl font-bold text-white mb-3">
            Great! Let&apos;s plan your food journey through {destination}.
          </h3>

          <p className="text-stone-300 text-sm sm:text-base font-light leading-relaxed mb-6">
            We have locked in <span className="font-semibold text-white">{destination}</span> as your destination. 
            In the upcoming phase, our AI engine will craft a complete hour-by-hour culinary guide with authentic restaurant tables and hidden market stalls.
          </p>

          {/* Taste Preview Blueprint */}
          <div className="bg-white/5 border border-white/10 rounded-2xl p-4 mb-6 space-y-2.5">
            <p className="text-xs font-semibold text-stone-400 uppercase tracking-wider flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-[#e5a93c]" />
              Sample Itinerary Stages for {destination}
            </p>
            <div className="grid grid-cols-2 gap-2 text-xs text-stone-300">
              <div className="flex items-center gap-2 p-2 rounded-lg bg-black/30 border border-white/5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#e5a93c]" />
                <span>Morning Market & Espresso</span>
              </div>
              <div className="flex items-center gap-2 p-2 rounded-lg bg-black/30 border border-white/5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#e06d44]" />
                <span>Signature Midday Feast</span>
              </div>
              <div className="flex items-center gap-2 p-2 rounded-lg bg-black/30 border border-white/5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#e5a93c]" />
                <span>Afternoon Sweet & Tea</span>
              </div>
              <div className="flex items-center gap-2 p-2 rounded-lg bg-black/30 border border-white/5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#e06d44]" />
                <span>Dinner & Night Market</span>
              </div>
            </div>
          </div>

          {/* Phase Notice */}
          <div className="flex items-start space-x-2 text-xs text-stone-400 bg-amber-500/10 border border-amber-500/20 rounded-xl p-3 mb-6">
            <Info className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <span>
              <strong>Phase 2 Active:</strong> Frontend interface and motion design are complete. Full AI itinerary generation, restaurant APIs, and maps will unlock in future phases.
            </span>
          </div>

          {/* Action Button */}
          <button
            onClick={onClose}
            className="w-full py-3.5 rounded-xl bg-white text-[#0f0e0d] font-semibold text-sm hover:bg-[#e5a93c] transition-colors cursor-pointer"
          >
            Continue Exploring TasteTrail
          </button>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
