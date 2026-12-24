import { motion } from 'framer-motion'

export default function StoryDivider({ subtitle, quote, description, id }) {
  return (
    <section id={id} className="py-20 sm:py-28 px-4 sm:px-6 relative overflow-hidden">
      <div className="max-w-4xl mx-auto text-center">
        {subtitle && (
          <motion.p
            initial={{ opacity: 0, y: 15 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-80px" }}
            transition={{ duration: 0.6 }}
            className="text-xs uppercase tracking-[0.3em] text-[#e5a93c] font-semibold mb-4"
          >
            {subtitle}
          </motion.p>
        )}

        <motion.h2
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-80px" }}
          transition={{ duration: 0.8, delay: 0.1 }}
          className="font-serif text-3xl sm:text-4xl md:text-5xl lg:text-6xl text-stone-100 font-bold tracking-tight leading-tight mb-6"
        >
          &ldquo;{quote}&rdquo;
        </motion.h2>

        {description && (
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-80px" }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="text-stone-400 text-sm sm:text-base max-w-xl mx-auto font-light leading-relaxed"
          >
            {description}
          </motion.p>
        )}

        {/* Decorative thin gold line */}
        <motion.div
          initial={{ scaleX: 0 }}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, delay: 0.3 }}
          className="w-24 h-[1px] bg-gradient-to-r from-transparent via-[#e5a93c]/60 to-transparent mx-auto mt-10"
        />
      </div>
    </section>
  )
}
