// src/app/(site)/page.tsx
import Link from 'next/link'
import { ArrowRight } from 'lucide-react'
import Image from '@/components/ui/Image'

// src/app/(site)/page.tsx
export default function HomePage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="bg-gradient-to-r from-primary-50 to-primary-100 py-20">
        <div className="container mx-auto px-4">
          <div className="max-w-3xl">
            <h1 className="text-5xl font-bold text-gray-900 mb-6">
              Premium Electronics for Modern Life
            </h1>
            <p className="text-xl text-gray-600 mb-8">
              Discover our curated collection of high-quality laptops, headphones, monitors, and more.
            </p>
            <Link
              href="/products"
              className="inline-flex items-center gap-2 bg-primary-600 text-white px-8 py-4 rounded-lg hover:bg-primary-700 transition-all text-lg font-semibold"
            >
              Shop Now <ArrowRight className="ml-2" />
            </Link>
          </div>
        </div>
      </section>

      {/* Categories Section */}
      <section className="py-16 bg-white">
        <div className="container mx-auto px-4">
          <h2 className="text-3xl font-bold mb-12 text-center">Shop by Category</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {categories.map((category) => (
              <Link
                key={category.name}
                href={`/products?category=${category.slug}`}
                className="group relative overflow-hidden rounded-xl shadow-soft hover:shadow-lg transition-all duration-300"
              >
                <div className="aspect-square relative bg-gray-100">
                  <Image
                    src={category.image}
                    alt={category.name}
                    fill
                    className="object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
                  <div className="absolute bottom-0 left-0 right-0 p-6">
                    <h3 className="text-xl font-semibold text-white">
                      {category.name}
                    </h3>
                    <p className="text-white/80 mt-2">
                      {category.description}
                    </p>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Featured Products Section */}
      <section className="py-16 bg-gray-50">
        <div className="container mx-auto px-4">
          <h2 className="text-3xl font-bold mb-12 text-center">Featured Products</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {/* Add ProductCard components here */}
          </div>
        </div>
      </section>

      {/* Newsletter Section */}
      <section className="py-16 bg-primary-600">
        <div className="container mx-auto px-4 text-center">
          <h2 className="text-3xl font-bold text-white mb-4">
            Stay Updated
          </h2>
          <p className="text-white/80 mb-8 max-w-2xl mx-auto">
            Subscribe to our newsletter for the latest products, deals, and tech news.
          </p>
          <form className="max-w-md mx-auto flex gap-4">
            <input
              type="email"
              placeholder="Enter your email"
              className="flex-1 px-4 py-3 rounded-lg focus:outline-none focus:ring-2 focus:ring-white"
            />
            <button
              type="submit"
              className="bg-white text-primary-600 px-6 py-3 rounded-lg font-semibold hover:bg-gray-100 transition-colors"
            >
              Subscribe
            </button>
          </form>
        </div>
      </section>
    </div>
  )
}

// Add categories data
const categories = [
  {
    name: 'Laptops',
    slug: 'laptops',
    description: 'Powerful machines for work and play',
    image: '/images/category-laptops.jpg', // You'll need to add these images
  },
  {
    name: 'Headphones',
    slug: 'headphones',
    description: 'Immersive audio experience',
    image: '/images/category-headphones.jpg',
  },
  {
    name: 'Monitors',
    slug: 'monitors',
    description: 'Crystal clear displays',
    image: '/images/category-monitors.jpg',
  },
  {
    name: 'Keyboards',
    slug: 'keyboards',
    description: 'Responsive typing experience',
    image: '/images/category-keyboards.jpg',
  },
]