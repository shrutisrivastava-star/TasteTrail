import { useState } from 'react'
import { motion } from 'framer-motion'
import { 
  Sparkles, 
  RotateCcw, 
  Clock, 
  Calendar, 
  Utensils, 
  Sunrise, 
  Sun, 
  Coffee, 
  Moon,
  Flame
} from 'lucide-react'
import RestaurantCard from './RestaurantCard'

const MEAL_CONFIG = {
  breakfast: {
    label: 'Breakfast',
    icon: Sunrise,
    badgeColor: 'text-amber-400 bg-amber-400/10 border-amber-400/20',
    headerSub: 'Morning Market & Breakfast Specialty',
  },
  lunch: {
    label: 'Lunch',
    icon: Sun,
    badgeColor: 'text-orange-400 bg-orange-400/10 border-orange-400/20',
    headerSub: 'Midday Culinary Exploration',
  },
  evening: {
    label: 'Evening Snack',
    icon: Coffee,
    badgeColor: 'text-yellow-400 bg-yellow-400/10 border-yellow-400/20',
    headerSub: 'Afternoon Tea, Street Bite & Aperitif',
  },
  dinner: {
    label: 'Dinner',
    icon: Moon,
    badgeColor: 'text-rose-400 bg-rose-400/10 border-rose-400/20',
    headerSub: 'Evening Feast & Night Tradition',
  },
}

export default function ItineraryView({ data, onPlanAgain }) {
  const [activeDay, setActiveDay] = useState('all')

  if (!data || !data.itinerary) return null

  // Extract all dishes for the "What Should I Try?" section
  const allDishes = data.itinerary.flatMap((day) => [
    { meal: 'Breakfast', dish: day.breakfast.dish, cuisine: day.breakfast.cuisine, why: day.breakfast.why_try },
    { meal: 'Lunch', dish: day.lunch.dish, cuisine: day.lunch.cuisine, why: day.lunch.why_try },
    { meal: 'Evening', dish: day.evening.dish, cuisine: day.evening.cuisine, why: day.evening.why_try },
    { meal: 'Dinner', dish: day.dinner.dish, cuisine: day.dinner.cuisine, why: day.dinner.why_try },
  ])

  // Get unique signature dishes (up to 6)
  const uniqueHighlights = Array.from(new Map(allDishes.map((item) => [item.dish, item])).values()).slice(0, 6)

  const displayedDays =
    activeDay === 'all'
      ? data.itinerary
      : data.itinerary.filter((d) => d.day === activeDay)

  return (
    <section id="itinerary-results" className="py-20 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
      {/* Header Banner */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7 }}
        className="relative rounded-3xl overflow-hidden bg-gradient-to-b from-[#1c1917] to-[#12100e] border border-white/15 p-8 sm:p-12 mb-16 shadow-2xl"
      >
        <div className="absolute top-0 right-0 w-80 h-80 bg-[#e06d44]/10 rounded-full blur-3xl pointer-events-none" />

        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 relative z-10">
          <div>
            <div className="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full bg-white/5 border border-white/10 text-xs font-semibold text-[#e5a93c] mb-4">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Personalized Culinary Blueprint</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-5xl lg:text-6xl font-bold text-white tracking-tight leading-tight">
              {data.destination} Food Itinerary
            </h1>
            <div className="flex flex-wrap items-center gap-3 mt-4 text-xs sm:text-sm text-stone-300">
              <span className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/5 border border-white/10">
                <Calendar className="w-3.5 h-3.5 text-[#e06d44]" />
                {data.days} {data.days === 1 ? 'Day' : 'Days'}
              </span>
              <span className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/5 border border-white/10">
                <Utensils className="w-3.5 h-3.5 text-[#e5a93c]" />
                Diet: {data.diet}
              </span>
              <span className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/5 border border-white/10">
                <Clock className="w-3.5 h-3.5 text-emerald-400" />
                4 Meals / Day
              </span>
            </div>
          </div>

          {/* Regenerate / Plan Again Button */}
          <div className="shrink-0">
            <button
              onClick={onPlanAgain}
              className="flex items-center space-x-2 px-6 py-3.5 rounded-full bg-white text-[#0f0e0d] hover:bg-[#e5a93c] text-xs sm:text-sm font-semibold transition-all shadow-lg hover:shadow-xl cursor-pointer group"
            >
              <RotateCcw className="w-4 h-4 transition-transform group-hover:-rotate-45" />
              <span>Plan Another Journey</span>
            </button>
          </div>
        </div>
      </motion.div>

      {/* "WHAT SHOULD I TRY?" Curated Highlights Section */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.15 }}
        className="mb-16 p-8 rounded-3xl bg-[#141312] border border-[#e5a93c]/20 shadow-xl relative overflow-hidden"
      >
        <div className="flex items-center space-x-2 text-xs uppercase tracking-widest text-[#e5a93c] font-semibold mb-2">
          <Flame className="w-4 h-4" />
          <span>Curated Signature Highlights</span>
        </div>
        <h2 className="font-serif text-2xl sm:text-3xl font-bold text-white mb-6">
          What Should I Try in {data.destination}?
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {uniqueHighlights.map((item, idx) => (
            <div
              key={idx}
              className="p-4 rounded-2xl bg-white/5 border border-white/5 hover:border-white/15 transition-all flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between text-[11px] text-stone-400 mb-1.5">
                  <span className="font-medium text-[#e06d44]">{item.cuisine}</span>
                  <span className="px-2 py-0.5 rounded-md bg-white/5">{item.meal}</span>
                </div>
                <h4 className="font-serif text-lg font-bold text-white mb-1.5">
                  {item.dish}
                </h4>
                <p className="text-stone-300 text-xs font-light line-clamp-2 leading-relaxed">
                  {item.why}
                </p>
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Day Selector Tabs */}
      {data.itinerary.length > 1 && (
        <div className="flex items-center space-x-2 overflow-x-auto pb-4 mb-10 border-b border-white/10 no-scrollbar">
          <button
            onClick={() => setActiveDay('all')}
            className={`px-5 py-2 rounded-full text-xs font-semibold whitespace-nowrap transition-all cursor-pointer ${
              activeDay === 'all'
                ? 'bg-[#e06d44] text-white shadow-md shadow-[#e06d44]/30'
                : 'bg-white/5 text-stone-300 hover:bg-white/10 hover:text-white'
            }`}
          >
            All Days ({data.days})
          </button>
          {data.itinerary.map((d) => (
            <button
              key={d.day}
              onClick={() => setActiveDay(d.day)}
              className={`px-5 py-2 rounded-full text-xs font-semibold whitespace-nowrap transition-all cursor-pointer ${
                activeDay === d.day
                  ? 'bg-[#e06d44] text-white shadow-md shadow-[#e06d44]/30'
                  : 'bg-white/5 text-stone-300 hover:bg-white/10 hover:text-white'
              }`}
            >
              Day {d.day < 10 ? `0${d.day}` : d.day}
            </button>
          ))}
        </div>
      )}

      {/* Day By Day Meal Flow */}
      <div className="space-y-16">
        {displayedDays.map((dayPlan) => (
          <div key={dayPlan.day} className="space-y-6">
            {/* Day Header */}
            <div className="flex items-center space-x-4">
              <span className="font-serif text-3xl sm:text-4xl font-extrabold text-[#e5a93c]">
                DAY {dayPlan.day < 10 ? `0${dayPlan.day}` : dayPlan.day}
              </span>
              <div className="h-[1px] flex-1 bg-gradient-to-r from-[#e5a93c]/40 to-transparent" />
              <span className="text-xs text-stone-400 font-medium">
                {data.destination} • 4 Iconic Meals
              </span>
            </div>

            {/* 4 Meal Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {['breakfast', 'lunch', 'evening', 'dinner'].map((mealKey) => {
                const meal = dayPlan[mealKey]
                const cfg = MEAL_CONFIG[mealKey]
                const Icon = cfg.icon

                return (
                  <motion.article
                    key={mealKey}
                    whileHover={{ y: -4 }}
                    className="p-6 sm:p-7 rounded-3xl bg-[#151413] border border-white/10 hover:border-white/20 transition-all shadow-xl flex flex-col justify-between group"
                  >
                    <div>
                      {/* Top Meal Header */}
                      <div className="flex items-center justify-between mb-4">
                        <div className="flex items-center space-x-2.5">
                          <div className="w-8 h-8 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center text-[#e5a93c]">
                            <Icon className="w-4 h-4" />
                          </div>
                          <div>
                            <span className="text-xs font-bold uppercase tracking-wider text-stone-300">
                              {cfg.label}
                            </span>
                            <p className="text-[11px] text-stone-400 font-light">
                              {cfg.headerSub}
                            </p>
                          </div>
                        </div>

                        {/* Timing Badge */}
                        <div className="flex items-center space-x-1 text-[11px] text-stone-300 bg-white/5 px-2.5 py-1 rounded-full border border-white/5 font-mono">
                          <Clock className="w-3 h-3 text-[#e5a93c]" />
                          <span>{meal.recommended_time}</span>
                        </div>
                      </div>

                      {/* Dish Name */}
                      <h3 className="font-serif text-2xl font-bold text-white mb-2 group-hover:text-[#f4cf8f] transition-colors">
                        {meal.dish}
                      </h3>

                      {/* Cuisine & Approximate Price */}
                      <div className="flex flex-wrap items-center gap-2 mb-4">
                        <span className="text-xs px-2.5 py-0.5 rounded-md bg-[#e06d44]/15 border border-[#e06d44]/30 text-[#e06d44] font-medium">
                          {meal.cuisine}
                        </span>
                        {meal.origin_cuisine && meal.origin_cuisine !== meal.cuisine && (
                          <span className="text-xs px-2.5 py-0.5 rounded-md bg-stone-500/10 border border-stone-500/20 text-stone-300 font-light" title={`Culinary Origin: ${meal.origin_cuisine}`}>
                            Origin: {meal.origin_cuisine}
                          </span>
                        )}
                        <span className="text-xs px-2.5 py-0.5 rounded-md bg-white/5 border border-white/10 text-stone-300 font-mono">
                          Est. Price: {meal.approximate_price}
                        </span>
                      </div>

                      {/* Description */}
                      <p className="text-stone-300 text-sm font-light leading-relaxed mb-4">
                        {meal.description}
                      </p>

                      {/* Why Try Highlight Box */}
                      <div className="p-3.5 rounded-2xl bg-black/40 border border-white/5 mt-2">
                        <p className="text-[11px] uppercase tracking-wider text-[#e5a93c] font-semibold mb-1 flex items-center gap-1">
                          <Sparkles className="w-3 h-3" />
                          Why You Must Try It
                        </p>
                        <p className="text-stone-300 text-xs font-light italic leading-relaxed">
                          &ldquo;{meal.why_try}&rdquo;
                        </p>
                      </div>
                    </div>

                    {/* Verified Food Experience Card / Area Fallback */}
                    <RestaurantCard experience={meal.food_experience} restaurant={meal.restaurant} />
                  </motion.article>
                )
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Bottom Action Footer */}
      <div className="mt-20 text-center border-t border-white/10 pt-10 flex flex-col items-center">
        <p className="text-stone-400 text-sm font-light mb-4">
          Ready to explore another culinary capital?
        </p>
        <button
          onClick={onPlanAgain}
          className="flex items-center space-x-2 px-8 py-3.5 rounded-full bg-gradient-to-r from-[#e06d44] to-[#e5a93c] text-[#0f0e0d] font-bold text-sm shadow-xl shadow-[#e06d44]/25 hover:shadow-[#e06d44]/40 transition-all cursor-pointer"
        >
          <RotateCcw className="w-4 h-4" />
          <span>Generate Another Journey</span>
        </button>
      </div>
    </section>
  )
}
