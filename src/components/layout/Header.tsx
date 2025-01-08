// src/components/layout/Header.tsx
'use client'

import Link from 'next/link'
import { ShoppingCart, Search, Menu, X } from 'lucide-react'
import { useState } from 'react'
import { useCart } from '@/context/store'
import Image from 'next/image'

export default function Header() {
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const { items } = useCart()

  const cartItemsCount = items.reduce((total, item) => total + item.quantity, 0)

  return (
    <header className="bg-white border-b border-gray-200">
      <div className="container mx-auto px-4">
        <div className="flex items-center justify-between h-20">
          {/* Logo */}
          <Link href="/" className="text-2xl font-bold text-primary-600 flex items-center">
            <span className="sr-only">Seedface</span>
            <Image src="/logo.svg" alt="Seedface" width={120} height={32} />
          </Link>

          {/* Desktop Navigation */}
          <nav className="hidden md:flex items-center space-x-8">
            <Link 
              href="/products" 
              className="text-gray-600 hover:text-primary-600 transition-colors font-medium"
            >
              Products
            </Link>
            <Link 
              href="/blog" 
              className="text-gray-600 hover:text-primary-600 transition-colors font-medium"
            >
              Blog
            </Link>
          </nav>

          {/* Right Side Icons */}
          <div className="flex items-center space-x-4">
            <button className="p-2 text-gray-600 hover:text-primary-600 transition-colors rounded-full hover:bg-gray-100">
              <Search size={24} />
            </button>
            
            <Link 
              href="/cart" 
              className="p-2 text-gray-600 hover:text-primary-600 transition-colors rounded-full hover:bg-gray-100 relative"
            >
              <ShoppingCart size={24} />
              {cartItemsCount > 0 && (
                <span className="absolute -top-1 -right-1 bg-primary-600 text-white text-xs font-bold rounded-full w-5 h-5 flex items-center justify-center">
                  {cartItemsCount}
                </span>
              )}
            </Link>

            <button 
              className="md:hidden p-2 text-gray-600 hover:text-primary-600 transition-colors"
              onClick={() => setIsMenuOpen(!isMenuOpen)}
            >
              {isMenuOpen ? <X size={24} /> : <Menu size={24} />}
            </button>
          </div>
        </div>

        {/* Mobile Navigation */}
        {isMenuOpen && (
          <div className="md:hidden py-4">
            <nav className="flex flex-col space-y-4">
              <Link 
                href="/products" 
                className="text-gray-600 hover:text-primary-600 transition-colors px-4 py-2 hover:bg-gray-50 rounded-lg"
              >
                Products
              </Link>
              <Link 
                href="/blog" 
                className="text-gray-600 hover:text-primary-600 transition-colors px-4 py-2 hover:bg-gray-50 rounded-lg"
              >
                Blog
              </Link>
            </nav>
          </div>
        )}
      </div>
    </header>
  )
}