import { motion } from 'framer-motion'
import { Map, Sliders, Utensils, CheckCircle2 } from 'lucide-react'

const STEPS = [
  {
    number: '01',
    title: 'Choose your destination',
    description:
      'Enter any world city, historic province, or hidden culinary coast. From bustling metropolis street markets to quiet countryside vineyards, TasteTrail zeroes in on local flavors.',
    icon: Map,
    detail: 'Global culinary database mapping verified iconic dishes and secret neighborhood eats.',
  },
  {
    number: '02',
    title: 'Tell us your preferences',
    description:
      'Select your travel pace, budget, and cravings. Whether you desire sizzling street stalls, Michelin omakase, plant-forward cuisine, or sweet patisseries, your journey adapts to you.',
    icon: Sliders,
    detail: 'Dietary filters, spice tolerances, local specialties, and experiential pacing.',
  },
  {
    number: '03',
    title: 'Get your food journey',
    description:
      'Receive a curated, day-by-day gastronomic itinerary featuring breakfast spots, midday feasts, afternoon tea/snack pauses, dinner reservations, and midnight street bites.',
    icon: Utensils,
    detail: 'Timing tips, signature dish recommendations, and authentic dining etiquette.',
  },
]

export default function HowItWorks() {
  return (
    <section id="how-it-works" className="py-24 sm:py-32 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto relative">
      {/* Ambient background glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-[#e06d44]/5 rounded-full blur-3xl pointer-events-none" />

      {/* Header */}
      <div className="text-center max-w-3xl mx-auto mb-20">
        <motion.p
          initial={{ opacity: 0, y: 15 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.6 }}
          className="text-xs uppercase tracking-[0.25em] text-[#e5a93c] font-semibold mb-3"
        >
          The Curation Process
        </motion.p>
        <motion.h2
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.8, delay: 0.1 }}
          className="font-serif text-3xl sm:text-5xl font-bold tracking-tight text-white mb-6"
        >
          How TasteTrail Works
        </motion.h2>
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="text-stone-400 text-sm sm:text-base font-light leading-relaxed"
        >
          Crafting an unforgettable culinary adventure is an art. We replace endless review-reading with an intentional, flavor-led itinerary.
        </motion.p>
      </div>

      {/* 3 Step Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        {STEPS.map((step, idx) => {
          const Icon = step.icon
          return (
            <motion.div
              key={step.number}
              initial={{ opacity: 0, y: 30 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-60px" }}
              transition={{ duration: 0.7, delay: idx * 0.2 }}
              whileHover={{ y: -8 }}
              className="relative p-8 rounded-3xl bg-[#141312] border border-white/10 hover:border-[#e06d44]/40 transition-all duration-300 shadow-xl flex flex-col justify-between group"
            >
              <div>
                {/* Top Number & Icon */}
                <div className="flex items-center justify-between mb-8">
                  <span className="font-serif text-3xl sm:text-4xl font-bold text-stone-600 group-hover:text-[#e5a93c] transition-colors">
                    {step.number}
                  </span>
                  <div className="w-12 h-12 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-[#e06d44] group-hover:bg-[#e06d44] group-hover:text-white transition-all duration-300">
                    <Icon className="w-6 h-6" />
                  </div>
                </div>

                {/* Step Title */}
                <h3 className="font-serif text-xl sm:text-2xl font-bold text-white mb-4">
                  {step.title}
                </h3>

                {/* Description */}
                <p className="text-stone-300 text-sm font-light leading-relaxed mb-6">
                  {step.description}
                </p>
              </div>

              {/* Bottom Feature Detail */}
              <div className="pt-4 border-t border-white/5 flex items-start space-x-2 text-xs text-stone-400">
                <CheckCircle2 className="w-4 h-4 text-[#e5a93c] shrink-0 mt-0.5" />
                <span>{step.detail}</span>
              </div>
            </motion.div>
          )
        })}
      </div>
    </section>
  )
}
