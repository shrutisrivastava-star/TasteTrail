import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { UtensilsCrossed, Sparkles, CheckCircle2, Loader2 } from 'lucide-react'

const PROGRESS_STAGES = [
  { id: 1, label: (city) => `Understanding ${city}` },
  { id: 2, label: () => 'Discovering local food' },
  { id: 3, label: () => 'Building your food journey' },
  { id: 4, label: () => 'Adding food places' },
  { id: 5, label: () => 'Final quality check' },
]

export default function LoadingJourney({ destination, days, diet }) {
  const [stageIndex, setStageIndex] = useState(0)

  useEffect(() => {
    // Advance through the 5 actual backend pipeline stages
    const timer = setInterval(() => {
      setStageIndex((prev) => (prev < PROGRESS_STAGES.length - 1 ? prev + 1 : prev))
    }, 1800)
    return () => clearInterval(timer)
  }, [])

  const currentStage = PROGRESS_STAGES[stageIndex]
  const currentLabel = currentStage.label(destination || 'Destination')

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-xl">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="max-w-md w-full text-center flex flex-col items-center"
      >
        {/* Animated pulsing culinary badge */}
        <div className="relative mb-6">
          <motion.div
            animate={{
              scale: [1, 1.25, 1],
              opacity: [0.3, 0.7, 0.3],
            }}
            transition={{
              duration: 2.2,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
            className="absolute -inset-4 rounded-full bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] blur-xl opacity-40 pointer-events-none"
          />
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 18, repeat: Infinity, ease: 'linear' }}
            className="w-20 h-20 rounded-full bg-gradient-to-tr from-[#e06d44] to-[#e5a93c] flex items-center justify-center text-white shadow-2xl relative z-10"
          >
            <UtensilsCrossed className="w-9 h-9 text-[#0f0e0d]" />
          </motion.div>
        </div>

        {/* Destination & Meta Pills */}
        <div className="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/15 text-xs text-stone-300 font-medium mb-5">
          <Sparkles className="w-3.5 h-3.5 text-[#e5a93c]" />
          <span>{destination} • {days} {days === 1 ? 'Day' : 'Days'} • {diet}</span>
        </div>

        {/* Dynamic Pipeline Progress Headline */}
        <h3 className="font-serif text-2xl sm:text-3xl font-bold text-white mb-2 tracking-tight">
          Curating Your Food Journey
        </h3>

        {/* Active Stage Label */}
        <div className="h-8 flex items-center justify-center mb-6">
          <AnimatePresence mode="wait">
            <motion.p
              key={stageIndex}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.3 }}
              className="text-[#f4cf8f] text-sm sm:text-base font-medium flex items-center gap-2"
            >
              <Loader2 className="w-4 h-4 animate-spin text-[#e06d44]" />
              <span>{currentLabel}</span>
            </motion.p>
          </AnimatePresence>
        </div>

        {/* Real Progress Stages List */}
        <div className="w-full max-w-xs space-y-2 text-left bg-white/[0.03] border border-white/10 rounded-2xl p-4 mb-4">
          {PROGRESS_STAGES.map((stg, idx) => {
            const isDone = idx < stageIndex
            const isCurrent = idx === stageIndex
            return (
              <div
                key={stg.id}
                className={`flex items-center gap-2.5 text-xs transition-colors ${
                  isCurrent
                    ? 'text-white font-medium'
                    : isDone
                    ? 'text-stone-400'
                    : 'text-stone-600'
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                ) : isCurrent ? (
                  <div className="w-4 h-4 rounded-full border-2 border-[#e5a93c] border-t-transparent animate-spin shrink-0" />
                ) : (
                  <div className="w-4 h-4 rounded-full border border-white/10 shrink-0" />
                )}
                <span>{stg.label(destination || 'Destination')}</span>
              </div>
            )
          })}
        </div>
      </motion.div>
    </div>
  )
}
