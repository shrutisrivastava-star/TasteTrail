import { motion } from 'framer-motion'
import { ArrowUpRight, Sparkles } from 'lucide-react'

const DESTINATIONS = [
  {
    name: 'Mumbai',
    country: 'India',
    tag: 'Coastal Spice & Street Alchemy',
    description:
      'From buttery Pav Bhaji by the Arabian Sea and crunchy Sev Puri stalls to heritage Irani cafés serving aromatic chai and bun maska, Mumbai is an unyielding explosion of sensory delight.',
    specialties: ['Pav Bhaji', 'Vada Pav', 'Irani Chai', 'Malvani Curry'],
    highlight: 'Iconic Street Markets',
    image: 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=1200&q=80',
    aspect: 'lg:col-span-7',
  },
  {
    name: 'Tokyo',
    country: 'Japan',
    tag: 'Precision Gastronomy & Alley Izakayas',
    description:
      'Wander through lantern-lit yokocho alleys to find 8-seat ramen counters, master-crafted Edomae sushi at dawn, and smoky yakitori grilled over white binchotan charcoal.',
    specialties: ['Tonkotsu Ramen', 'Tsukiji Sushi', 'Binchotan Yakitori', 'Matcha'],
    highlight: 'Omakase & Hidden Stalls',
    image: 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=1200&q=80',
    aspect: 'lg:col-span-5',
  },
  {
    name: 'Paris',
    country: 'France',
    tag: 'Bistronomy & Golden Boulangeries',
    description:
      'Awaken to warm, flaky butter croissants from historic stone ovens, linger over natural wine and duck confit in candlelit bistros, and experience timeless pastry artistry.',
    specialties: ['Croissant au Beurre', 'Beef Bourguignon', 'Natural Wines', 'Tarte Tatin'],
    highlight: 'Classic Pavement Dining',
    image: 'https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=1200&q=80',
    aspect: 'lg:col-span-5',
  },
  {
    name: 'Bangkok',
    country: 'Thailand',
    tag: 'Night Market Wok Fire & Royal Curries',
    description:
      'Witness roaring wok flames cooking blistered Pad Thai, aromatic green papaya salads pounded fresh in stone mortars, and luscious mango sticky rice drizzled with warm coconut cream.',
    specialties: ['Pad Thai Goong', 'Tom Yum', 'Som Tum', 'Mango Sticky Rice'],
    highlight: 'Night Market Heat',
    image: 'https://images.unsplash.com/photo-1559314809-0d155014e29e?auto=format&fit=crop&w=1200&q=80',
    aspect: 'lg:col-span-7',
  },
]

export default function DestinationShowcase({ onSelectDestination }) {
  return (
    <section id="destinations" className="py-24 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
      {/* Section Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-6">
        <div>
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.6 }}
            className="flex items-center space-x-2 text-xs uppercase tracking-widest text-[#e5a93c] font-semibold mb-3"
          >
            <Sparkles className="w-4 h-4" />
            <span>Featured Destinations</span>
          </motion.div>
          <motion.h2
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.8, delay: 0.1 }}
            className="font-serif text-3xl sm:text-5xl font-bold tracking-tight text-white leading-tight"
          >
            Discover Your Next Food Journey
          </motion.h2>
        </div>
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="text-stone-400 text-sm sm:text-base max-w-md font-light leading-relaxed"
        >
          Four legendary epicurean capitals. Click any destination to preview a personalized culinary route.
        </motion.p>
      </div>

      {/* Editorial Destination Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {DESTINATIONS.map((dest, idx) => (
          <motion.article
            key={dest.name}
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.7, delay: idx * 0.15 }}
            whileHover={{ y: -6 }}
            className={`group relative rounded-3xl overflow-hidden bg-[#161513] border border-white/10 shadow-2xl flex flex-col justify-end min-h-[460px] sm:min-h-[520px] p-6 sm:p-8 cursor-pointer ${dest.aspect}`}
            onClick={() => onSelectDestination(dest.name)}
          >
            {/* Background Image with Zoom on Hover */}
            <div className="absolute inset-0 z-0 overflow-hidden">
              <motion.img
                src={dest.image}
                alt={dest.name}
                className="w-full h-full object-cover object-center group-hover:scale-105 transition-transform duration-700 ease-out brightness-90"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#0f0e0d] via-[#0f0e0d]/60 to-transparent" />
              <div className="absolute inset-0 bg-black/20 group-hover:bg-black/10 transition-colors duration-500" />
            </div>

            {/* Top Badge */}
            <div className="absolute top-6 left-6 right-6 z-10 flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-wider font-semibold px-3 py-1 rounded-full bg-black/60 backdrop-blur-md text-stone-200 border border-white/15">
                {dest.highlight}
              </span>
              <div className="w-10 h-10 rounded-full bg-white/10 backdrop-blur-md border border-white/20 flex items-center justify-center text-white group-hover:bg-[#e06d44] group-hover:border-[#e06d44] group-hover:text-white transition-all duration-300">
                <ArrowUpRight className="w-5 h-5 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform" />
              </div>
            </div>

            {/* Content Body */}
            <div className="relative z-10 mt-auto">
              <p className="text-xs uppercase tracking-widest text-[#e5a93c] font-semibold mb-2">
                {dest.country} — {dest.tag}
              </p>
              <h3 className="font-serif text-3xl sm:text-4xl font-bold text-white mb-3">
                {dest.name}
              </h3>
              <p className="text-stone-300 text-sm sm:text-base font-light line-clamp-3 mb-5 leading-relaxed">
                {dest.description}
              </p>

              {/* Specialties Pill Badges */}
              <div className="flex flex-wrap gap-1.5 pt-2 border-t border-white/10">
                {dest.specialties.map((item) => (
                  <span
                    key={item}
                    className="text-[11px] text-stone-300 bg-white/5 backdrop-blur-sm px-2.5 py-1 rounded-lg border border-white/5"
                  >
                    {item}
                  </span>
                ))}
              </div>
            </div>
          </motion.article>
        ))}
      </div>
    </section>
  )
}
