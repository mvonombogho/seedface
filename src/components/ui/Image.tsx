// src/components/ui/Image.tsx
'use client'

import { useState } from 'react'
import NextImage from 'next/image'

interface ImageProps {
  src: string
  alt: string
  className?: string
  width?: number
  height?: number
  fill?: boolean
  sizes?: string
}

export default function Image({ src, alt, className = '', ...props }: ImageProps) {
  const [error, setError] = useState(false)

  return (
    <NextImage
      src={error ? '/images/placeholder.jpg' : src}
      alt={alt}
      className={`duration-700 ease-in-out ${className}`}
      onError={() => setError(true)}
      {...props}
    />
  )
}