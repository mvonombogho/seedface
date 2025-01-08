// src/components/products/ProductFilters.tsx
'use client'

import { useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'

interface ProductFiltersProps {
  initialCategory?: string;
}

export default function ProductFilters({ initialCategory }: ProductFiltersProps) {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [priceRange, setPriceRange] = useState<[number, number]>([0, 5000])
  const currentCategory = searchParams.get('category') || initialCategory

  const categories = [
    { id: 'laptops', name: 'Laptops' },
    { id: 'headphones', name: 'Headphones' },
    { id: 'monitors', name: 'Monitors' },
    { id: 'keyboards', name: 'Keyboards' }
  ]

  const handleCategoryChange = (categoryId: string) => {
    const params = new URLSearchParams(searchParams.toString())
    params.set('category', categoryId)
    router.push(`/products?${params.toString()}`)
  }

  return (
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
                value={category.id}
                checked={currentCategory === category.id}
                onChange={() => handleCategoryChange(category.id)}
                className="w-4 h-4 text-primary-600 border-gray-300 focus:ring-primary-500"
              />
              <label 
                htmlFor={category.id}
                className="ml-2 text-gray-600 cursor-pointer"
              >
                {category.name}
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Price Range */}
      <div>
        <h3 className="text-lg font-semibold mb-4">Price Range</h3>
        <div className="space-y-4">
          <input
            type="range"
            min="0"
            max="5000"
            value={priceRange[1]}
            onChange={(e) => setPriceRange([priceRange[0], parseInt(e.target.value)])}
            className="w-full"
          />
          <div className="flex justify-between text-sm text-gray-600">
            <span>${priceRange[0]}</span>
            <span>${priceRange[1]}</span>
          </div>
        </div>
      </div>

      {/* Stock Status */}
      <div>
        <h3 className="text-lg font-semibold mb-4">Availability</h3>
        <div className="space-y-2">
          <div className="flex items-center">
            <input
              type="checkbox"
              id="inStock"
              className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
            />
            <label htmlFor="inStock" className="ml-2 text-gray-600">
              In Stock Only
            </label>
          </div>
        </div>
      </div>

      {/* Clear Filters */}
      <button
        onClick={() => router.push('/products')}
        className="w-full bg-gray-100 text-gray-600 py-2 rounded-lg hover:bg-gray-200 transition-colors"
      >
        Clear Filters
      </button>
    </div>
  )
}