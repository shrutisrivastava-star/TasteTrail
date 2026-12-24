import { useState, useEffect } from 'react'
import Navbar from './components/Navbar'
import Hero from './components/Hero'
import StoryDivider from './components/StoryDivider'
import DestinationShowcase from './components/DestinationShowcase'
import HowItWorks from './components/HowItWorks'
import FinalCTA from './components/FinalCTA'
import Footer from './components/Footer'
import TripConfigModal from './components/TripConfigModal'
import LoadingJourney from './components/LoadingJourney'
import ItineraryView from './components/ItineraryView'

const QUICK_DESTINATIONS = ['Mumbai', 'Tokyo', 'Paris', 'Bangkok']

export default function App() {
  const [destination, setDestination] = useState('')
  const [days, setDays] = useState(3)
  const [diet, setDiet] = useState('No preference')
  const [isConfigModalOpen, setIsConfigModalOpen] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [itineraryData, setItineraryData] = useState(null)
  const [apiStatus, setApiStatus] = useState({ connected: false, data: null, error: null })

  // Check Phase 1 FastAPI backend connection
  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP error ${res.status}`)
        return res.json()
      })
      .then((data) => {
        if (data.status === 'ok') {
          setApiStatus({ connected: true, data, error: null })
        }
      })
      .catch((err) => {
        setApiStatus({ connected: false, data: null, error: err.message })
      })
  }, [])

  const handlePlanSubmit = (dest) => {
    const target = dest || destination
    if (!target.trim()) return
    setDestination(target.trim())
    setError(null)
    setIsConfigModalOpen(true)
  }

  const handleSelectDestination = (cityName) => {
    setDestination(cityName)
    setError(null)
    setIsConfigModalOpen(true)
  }

  const handleGenerateItinerary = async ({ destination: targetDest, days: targetDays, diet: targetDiet }) => {
    setIsLoading(true)
    setError(null)

    try {
      const response = await fetch('http://localhost:8000/api/generate-itinerary', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          destination: targetDest,
          days: targetDays,
          diet: targetDiet,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to curate food journey. Please try again.')
      }

      setItineraryData(data)
      setIsConfigModalOpen(false)

      // Smooth scroll to generated results after short delay
      setTimeout(() => {
        const el = document.getElementById('itinerary-results')
        if (el) {
          el.scrollIntoView({ behavior: 'smooth' })
        }
      }, 100)
    } catch (err) {
      setError(err.message || 'An unexpected error occurred while generating the itinerary.')
    } finally {
      setIsLoading(false)
    }
  }

  const handlePlanAgain = () => {
    setItineraryData(null)
    setIsConfigModalOpen(true)
    scrollToPlanner()
  }

  const scrollToPlanner = () => {
    const el = document.getElementById('planner')
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' })
      setTimeout(() => {
        const input = el.querySelector('input')
        if (input) input.focus()
      }, 400)
    }
  }

  return (
    <div className="min-h-screen bg-[#0f0e0d] text-[#f7f4ed] selection:bg-[#e06d44] selection:text-white relative">
      {/* Top Fixed Blur Navbar */}
      <Navbar apiStatus={apiStatus} onPlanClick={scrollToPlanner} />

      {/* 1. Cinematic Hero with Interactive Destination Planner */}
      <Hero
        destination={destination}
        setDestination={setDestination}
        onSubmit={handlePlanSubmit}
        quickDestinations={QUICK_DESTINATIONS}
      />

      {/* Generated Itinerary Section (appears when itineraryData exists) */}
      {itineraryData && (
        <ItineraryView data={itineraryData} onPlanAgain={handlePlanAgain} />
      )}

      {/* 2. Scroll Storytelling Interlude 1 */}
      <StoryDivider
        subtitle="The Culinary Perspective"
        quote="Your next food adventure starts here."
        description="A city reveals its true identity at the table. From morning smoke rising over street cauldrons to candlelit evening cellars, we guide your palate through the heart of world cultures."
      />

      {/* 3. Destination Showcase (Mumbai, Tokyo, Paris, Bangkok) */}
      <DestinationShowcase onSelectDestination={handleSelectDestination} />

      {/* 4. Scroll Storytelling Interlude 2 */}
      <StoryDivider
        id="philosophy"
        subtitle="Savor The Journey"
        quote="Every destination has a taste."
        description="Taste isn't just sustenance—it's geography, ancestral spice trade routes, community memory, and culinary passion passed down across generations."
      />

      {/* 5. How It Works (3 Steps) */}
      <HowItWorks />

      {/* 6. Final Visual CTA */}
      <FinalCTA onStartExploring={scrollToPlanner} />

      {/* 7. Footer */}
      <Footer apiStatus={apiStatus} />

      {/* Interactive Trip Configuration Modal */}
      <TripConfigModal
        isOpen={isConfigModalOpen}
        onClose={() => {
          if (!isLoading) setIsConfigModalOpen(false)
        }}
        destination={destination}
        setDestination={setDestination}
        days={days}
        setDays={setDays}
        diet={diet}
        setDiet={setDiet}
        onGenerate={handleGenerateItinerary}
        isLoading={isLoading}
        error={error}
      />

      {/* Cinematic Loading Overlay */}
      {isLoading && (
        <LoadingJourney
          destination={destination}
          days={days}
          diet={diet}
        />
      )}
    </div>
  )
}
