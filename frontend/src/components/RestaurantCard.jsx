import { motion } from 'framer-motion'
import { 
  MapPin, 
  Clock, 
  Globe, 
  Phone, 
  Navigation, 
  ExternalLink,
  Star,
  Sparkles,
  Compass,
  Store,
  Coffee,
  ShoppingBag,
  Flame,
  Award
} from 'lucide-react'

// Experience Type presentation configuration (Phase 4I.1)
const EXPERIENCE_BADGES = {
  street_stall: {
    label: 'Street Food Stall',
    color: 'text-amber-400 bg-amber-400/10 border-amber-400/20',
    icon: Flame,
  },
  hawker: {
    label: 'Hawker Stall',
    color: 'text-amber-400 bg-amber-400/10 border-amber-400/20',
    icon: Flame,
  },
  food_cart: {
    label: 'Food Cart',
    color: 'text-amber-400 bg-amber-400/10 border-amber-400/20',
    icon: Flame,
  },
  sweet_shop: {
    label: 'Sweet Shop / Mithai Mart',
    color: 'text-rose-400 bg-rose-400/10 border-rose-400/20',
    icon: Sparkles,
  },
  bakery: {
    label: 'Artisan Bakery',
    color: 'text-yellow-400 bg-yellow-400/10 border-yellow-400/20',
    icon: Store,
  },
  cafe: {
    label: 'Cafe & Tea Room',
    color: 'text-teal-400 bg-teal-400/10 border-teal-400/20',
    icon: Coffee,
  },
  food_market: {
    label: 'Food Market & Bazaar',
    color: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20',
    icon: ShoppingBag,
  },
  food_street: {
    label: 'Food Street / Chowk',
    color: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20',
    icon: Compass,
  },
  food_area: {
    label: 'Destination Food Area',
    color: 'text-amber-300 bg-amber-400/15 border-amber-400/30',
    icon: MapPin,
  },
  culinary_district: {
    label: 'Culinary District',
    color: 'text-amber-300 bg-amber-400/15 border-amber-400/30',
    icon: Compass,
  },
  heritage_food_establishment: {
    label: 'Heritage Culinary Landmark',
    color: 'text-[#f4cf8f] bg-[#e5a93c]/15 border-[#e5a93c]/30',
    icon: Award,
  },
  heritage_establishment: {
    label: 'Heritage Culinary Landmark',
    color: 'text-[#f4cf8f] bg-[#e5a93c]/15 border-[#e5a93c]/30',
    icon: Award,
  },
  premium_restaurant: {
    label: 'Fine Regional Dining',
    color: 'text-purple-400 bg-purple-400/10 border-purple-400/20',
    icon: Award,
  },
  specialty_restaurant: {
    label: 'Specialty Restaurant',
    color: 'text-orange-400 bg-orange-400/10 border-orange-400/20',
    icon: Store,
  },
  local_restaurant: {
    label: 'Local Restaurant',
    color: 'text-stone-300 bg-white/5 border-white/10',
    icon: Store,
  },
  local_eatery: {
    label: 'Local Specialist Eatery',
    color: 'text-orange-400 bg-orange-400/10 border-orange-400/20',
    icon: Store,
  },
  specialty_food_shop: {
    label: 'Specialty Food Shop',
    color: 'text-teal-400 bg-teal-400/10 border-teal-400/20',
    icon: ShoppingBag,
  },
  restaurant: {
    label: 'Local Restaurant',
    color: 'text-stone-300 bg-white/5 border-white/10',
    icon: Store,
  },
  other_food_place: {
    label: 'Local Food Place',
    color: 'text-stone-300 bg-white/5 border-white/10',
    icon: Store,
  },
}

// Truthful Evidence Level Pills (Phase 4I.1)
const EVIDENCE_PILLS = {
  EXACT_DISH: {
    label: 'Dish Match',
    color: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/25',
  },
  CUISINE_MATCH: {
    label: 'Cuisine Match',
    color: 'text-blue-400 bg-blue-400/10 border-blue-400/25',
  },
  FOOD_CATEGORY_MATCH: {
    label: 'Category Match',
    color: 'text-teal-400 bg-teal-400/10 border-teal-400/25',
  },
  FOOD_AREA: {
    label: 'Food Area',
    color: 'text-amber-400 bg-amber-400/10 border-amber-400/25',
  },
  GENERAL_FOOD_PLACE: {
    label: 'Discovered Nearby',
    color: 'text-stone-400 bg-white/5 border-white/10',
  },
}

function formatAddress(item) {
  if (!item) return ''

  const line1 = item.address_line1?.trim()
  const line2 = item.address_line2?.trim()
  const city = item.city?.trim()
  const country = item.country?.trim()
  const full = item.address?.trim()

  if (line1 && line2 && line1 !== line2) {
    if (line2.startsWith(line1)) {
      return line2
    }
    return `${line1}, ${line2}`
  }

  if (line1) {
    if (city && !line1.toLowerCase().includes(city.toLowerCase())) {
      return `${line1}, ${city}`
    }
    return line1
  }

  if (full) {
    return full
  }

  const parts = [city, country].filter(Boolean)
  return parts.join(', ')
}

function formatDistance(distanceMeters) {
  if (distanceMeters == null || isNaN(distanceMeters) || distanceMeters <= 0) {
    return null
  }
  if (distanceMeters < 1000) {
    return `${Math.round(distanceMeters)} m away`
  }
  const km = distanceMeters / 1000
  return `${km.toFixed(1)} km away`
}

function cleanPhoneForTel(phone) {
  if (!phone) return ''
  return String(phone).replace(/[^0-9+]/g, '')
}

function getValidUrl(url) {
  if (!url || typeof url !== 'string') return null
  const trimmed = url.trim()
  if (!trimmed || trimmed === 'null' || trimmed === 'undefined') return null
  if (/^https?:\/\//i.test(trimmed)) {
    return trimmed
  }
  if (/^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/.test(trimmed)) {
    return `https://${trimmed}`
  }
  return null
}

export default function RestaurantCard({ experience, restaurant }) {
  const item = experience || restaurant

  // If no reliable food place exists, omit cleanly to preserve UI integrity
  if (!item || !item.name) {
    return null
  }

  const expType = item.type || 'restaurant'
  const badgeConfig = EXPERIENCE_BADGES[expType] || EXPERIENCE_BADGES.restaurant
  const BadgeIcon = badgeConfig.icon

  const formattedAddress = formatAddress(item)
  const distanceText = formatDistance(item.distance_meters)
  const validWebsite = getValidUrl(item.website)
  const validPhone = item.phone && String(item.phone).trim() ? String(item.phone).trim() : null
  
  // Directions link via Google Maps query
  const mapsQuery = encodeURIComponent(`${item.name} ${item.city || ''}`)
  const directionsUrl = `https://www.google.com/maps/search/?api=1&query=${mapsQuery}`

  const isAreaFallback = item.evidence_level === 'FOOD_AREA' || item.evidence_level === 'food_area_fallback' || item.type === 'food_area' || item.type === 'culinary_district'
  const evidencePill = EVIDENCE_PILLS[item.evidence_level] || (item.is_dish_match ? EVIDENCE_PILLS.EXACT_DISH : null)

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="mt-4 p-4 rounded-2xl bg-[#121110] border border-white/10 hover:border-white/20 transition-all shadow-md group/venue relative overflow-hidden flex flex-col justify-between"
    >
      <div>
        {/* Header row: "Where to Experience It" + Dynamic Experience Badge + Evidence Pill */}
        <div className="flex items-center justify-between gap-2 mb-2 flex-wrap">
          <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-stone-400 font-semibold">
            <MapPin className="w-3.5 h-3.5 text-[#e06d44]" />
            <span>Where to Experience It</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0 flex-wrap justify-end">
            {evidencePill && (
              <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-bold border tracking-wide ${evidencePill.color}`}>
                {evidencePill.label}
              </span>
            )}
            <div className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold border shrink-0 ${badgeConfig.color}`}>
              <BadgeIcon className="w-3 h-3" />
              <span>{badgeConfig.label}</span>
            </div>
          </div>
        </div>

        {/* Experience Name */}
        <h4 className="font-serif text-base sm:text-lg font-bold text-white mb-0.5 group-hover/venue:text-[#f4cf8f] transition-colors leading-snug break-words">
          {item.name}
        </h4>

        {/* Subtype indicator if present */}
        {item.subtype && (
          <p className="text-[11px] font-medium text-[#e5a93c] mb-1.5 tracking-wide">
            {item.subtype}
          </p>
        )}

        {/* Formatted Address */}
        {formattedAddress && (
          <p className="text-xs text-stone-400 font-light leading-relaxed mb-3 break-words">
            {formattedAddress}
          </p>
        )}

        {/* Compact Metadata Badges (Rating, Reviews, Distance, Opening Hours, Cuisine) */}
        <div className="flex flex-wrap items-center gap-2 mb-3 text-[11px]">
          {item.rating != null && item.rating > 0 && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-400/10 border border-amber-400/20 text-amber-300 font-medium">
              <Star className="w-3 h-3 fill-amber-400 text-amber-400" />
              <span>{item.rating.toFixed(1)}</span>
              {item.review_count && (
                <span className="text-[10px] text-amber-400/70">({item.review_count})</span>
              )}
            </span>
          )}

          {distanceText && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white/5 border border-white/5 text-stone-300 font-mono">
              <Navigation className="w-3 h-3 text-[#e5a93c]" />
              <span>{distanceText}</span>
            </span>
          )}

          {item.opening_hours && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white/5 border border-white/5 text-stone-300 font-mono">
              <Clock className="w-3 h-3 text-stone-400" />
              <span className="truncate max-w-[180px] sm:max-w-[240px]">{item.opening_hours}</span>
            </span>
          )}

          {item.cuisine && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-white/5 border border-white/5 text-stone-400 capitalize">
              {item.cuisine}
            </span>
          )}
        </div>

        {/* Why Experience Here / Exploration Note */}
        {item.why_experience_here && (
          <div className="p-2.5 rounded-xl bg-white/[0.03] border border-white/5 mb-3">
            <span className="text-[10px] uppercase tracking-wider text-[#e5a93c] font-semibold flex items-center gap-1 mb-0.5">
              <Sparkles className="w-2.5 h-2.5" />
              {isAreaFallback ? 'How to Explore' : 'Why Here'}
            </span>
            <p className="text-stone-300 text-xs font-light leading-relaxed">
              {item.why_experience_here}
            </p>
          </div>
        )}
      </div>

      <div>
        {/* Action Buttons: Directions, Website & Phone */}
        <div className="flex flex-wrap items-center gap-2 pt-2.5 border-t border-white/5">
          <a
            href={directionsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-stone-200 hover:text-white text-xs font-medium border border-white/10 transition-all cursor-pointer"
            aria-label={`Get directions to ${item.name}`}
          >
            <Compass className="w-3 h-3 text-[#e06d44]" />
            <span>Directions</span>
            <ExternalLink className="w-2.5 h-2.5 opacity-60" />
          </a>

          {validWebsite && (
            <a
              href={validWebsite}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-stone-200 hover:text-white text-xs font-medium border border-white/10 transition-all cursor-pointer"
              aria-label={`Visit official website for ${item.name}`}
            >
              <Globe className="w-3 h-3 text-[#e5a93c]" />
              <span>Website</span>
              <ExternalLink className="w-2.5 h-2.5 opacity-60" />
            </a>
          )}

          {validPhone && (
            <a
              href={`tel:${cleanPhoneForTel(validPhone)}`}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-stone-200 hover:text-white text-xs font-medium border border-white/10 transition-all cursor-pointer"
              aria-label={`Call ${item.name} at ${validPhone}`}
            >
              <Phone className="w-3 h-3 text-emerald-400" />
              <span className="truncate max-w-[140px]">{validPhone}</span>
            </a>
          )}
        </div>

        {/* Subtle ground source indicator */}
        <div className="mt-2 pt-1.5 border-t border-white/[0.03] flex items-center justify-between text-[10px] text-stone-500">
          <span>{isAreaFallback ? 'Destination Food Area' : 'Real Place Discovered'}</span>
          <span className="text-stone-600">{isAreaFallback ? 'TasteTrail Culinary Geography' : 'Geoapify POI Data'}</span>
        </div>
      </div>
    </motion.div>
  )
}
