import { motion } from 'framer-motion'
import { ArrowRight, Sparkles } from 'lucide-react'

export default function FinalCTA({ onStartExploring }) {
  return (
    <section className="py-24 sm:py-32 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
      <motion.div
        initial={{ opacity: 0, scale: 0.97 }}
        whileInView={{ opacity: 1, scale: 1 }}
        viewport={{ once: true, margin: "-80px" }}
        transition={{ duration: 0.9 }}
        className="relative rounded-3xl overflow-hidden bg-gradient-to-b from-[#1c1917] to-[#12100e] border border-[#e5a93c]/20 p-8 sm:p-16 lg:p-20 shadow-2xl text-center flex flex-col items-center justify-center"
      >
        {/* Background ambient lighting */}
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute -top-24 left-1/2 -translate-x-1/2 w-[600px] h-[350px] bg-gradient-to-b from-[#e06d44]/20 via-[#e5a93c]/10 to-transparent blur-3xl rounded-full" />
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_bottom,rgba(224,109,68,0.08),transparent_60%)]" />
        </div>

        {/* Small top badge */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6 }}
          className="relative z-10 inline-flex items-center space-x-2 px-4 py-1.5 rounded-full bg-[#e5a93c]/10 border border-[#e5a93c]/30 mb-8"
        >
          <Sparkles className="w-3.5 h-3.5 text-[#e5a93c]" />
          <span className="text-xs font-semibold uppercase tracking-widest text-[#e5a93c]">
            Start Your Culinary Odyssey
          </span>
        </motion.div>

        {/* Headline */}
        <motion.h2
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, delay: 0.1 }}
          className="relative z-10 font-serif text-3xl sm:text-5xl md:text-6xl font-bold text-white tracking-tight leading-tight max-w-3xl mb-6"
        >
          Where will your next meal take you?
        </motion.h2>

        {/* Subtitle */}
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="relative z-10 text-stone-300 text-base sm:text-lg max-w-xl font-light leading-relaxed mb-10"
        >
          Join food lovers uncovering hidden ramen stalls, sunset street chaat, candlelit Parisian bistros, and fiery night markets across the globe.
        </motion.p>

        {/* Action Button */}
        <motion.button
          onClick={onStartExploring}
          whileHover={{ scale: 1.04 }}
          whileTap={{ scale: 0.98 }}
          className="relative z-10 flex items-center space-x-3 px-9 py-4 rounded-full bg-gradient-to-r from-[#e06d44] to-[#e5a93c] text-[#0f0e0d] font-bold text-base shadow-xl shadow-[#e06d44]/30 hover:shadow-[#e06d44]/50 transition-all cursor-pointer group"
        >
          <span>Start Exploring</span>
          <ArrowRight className="w-5 h-5 transition-transform group-hover:translate-x-1" />
        </motion.button>
      </motion.div>
    </section>
  )
}
