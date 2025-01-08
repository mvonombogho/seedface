'use client'

import { useRouter, useSearchParams } from 'next/navigation'
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Filter, X } from 'lucide-react'

interface PriceRange {
  min: number
  max: number
}

const categories = [
  { id: 'laptops', name: 'Laptops' },
  { id: 'headphones', name: 'Headphones' },
  { id: 'monitors', name: 'Monitors' },
  { id: 'keyboards', name: 'Keyboards' }
]

const priceRanges: PriceRange[] = [
  { min: 0, max: 100 },
  { min: 100, max: 500 },
  { min: 500, max: 1000 },
  { min: 1000, max: 5000 },
]

export default function ProductFilters() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [isMobileFiltersOpen, setIsMobileFiltersOpen] = useState(false)

  const currentCategory = searchParams.get('category')
  const currentPriceRange = searchParams.get('price')
  const inStockOnly = searchParams.get('inStock') === 'true'

  const updateFilters = (params: Record<string, string | null>) => {
    const newSearchParams = new URLSearchParams(searchParams.toString())
    
    Object.entries(params).forEach(([key, value]) => {
      if (value === null) {
        newSearchParams.delete(key)
      } else {
        newSearchParams.set(key, value)
      }
    })

    router.push(`/products?${newSearchParams.toString()}`)
  }

  const clearFilters = () => {
    router.push('/products')
  }

  const FilterSection = () => (
    <div className="space-y-6">
      {/* Categories */}
      <div>
        <h3 className="text-lg font-semibold mb-4">Categories</h3>
        <div className="space-y-2">
          {categories.map((category) => (
            <div key={category.id} className="flex items-center">
              <input
                type="radio"
                id={category.id}
                name="category"
                checked={currentCategory === category.id}
                onChange={() => updateFilters({ category: category.id })}
                className="w-4 h-4 text-primary-600 border-gray-300 focus:ring-primary-500"
              />
              <label htmlFor={category.id} className="ml-2 text-gray-600">
                {category.name}
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Price Range */}
      <div>
        <h3 className="text-lg font-semibold mb-4">Price Range</h3>
        <div className="space-y-2">
          {priceRanges.map((range, index) => (
            <div key={index} className="flex items-center">
              <input
                type="radio"
                id={`price-${index}`}
                name="price"
                checked={currentPriceRange === `${range.min}-${range.max}`}
                onChange={() => updateFilters({ price: `${range.min}-${range.max}` })}
                className="w-4 h-4 text-primary-600 border-gray-300 focus:ring-primary-500"
              />
              <label htmlFor={`price-${index}`} className="ml-2 text-gray-600">
                ${range.min} - ${range.max}
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Availability */}
      <div>
        <h3 className="text-lg font-semibold mb-4">Availability</h3>
        <div className="flex items-center">
          <input
            type="checkbox"
            id="inStock"
            checked={inStockOnly}
            onChange={(e) => updateFilters({ inStock: e.target.checked ? 'true' : null })}
            className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
          />
          <label htmlFor="inStock" className="ml-2 text-gray-600">
            In Stock Only
          </label>
        </div>
      </div>

      {/* Clear Filters */}
      <button
        onClick={clearFilters}
        className="w-full bg-gray-100 text-gray-600 py-2 rounded-lg hover:bg-gray-200 transition-colors"
      >
        Clear Filters
      </button>
    </div>
  )

  return (
    <>
      {/* Desktop Filters */}
      <div className="hidden md:block">
        <FilterSection />
      </div>

      {/* Mobile Filters */}
      <div className="md:hidden">
        <button
          onClick={() => setIsMobileFiltersOpen(true)}
          className="flex items-center gap-2 text-gray-600 p-2 rounded-lg hover:bg-gray-100"
        >
          <Filter size={20} />
          Filters
        </button>

        {isMobileFiltersOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black bg-opacity-50 z-50"
            onClick={() => setIsMobileFiltersOpen(false)}
          >
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              className="absolute right-0 top-0 h-full w-80 bg-white p-6 overflow-y-auto"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-bold">Filters</h2>
                <button
                  onClick={() => setIsMobileFiltersOpen(false)}
                  className="p-2 text-gray-600 hover:text-gray-900"
                >
                  <X size={24} />
                </button>
              </div>
              <FilterSection />
            </motion.div>
          </motion.div>
        )}
      </div>
    </>
  )
}