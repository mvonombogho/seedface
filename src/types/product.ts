// src/types/product.ts
export interface Product {
  _id: string
  name: string
  slug: string
  price: number
  description: string
  category: string
  images: Array<{
    url: string
  }>
  stock: number
  featured: boolean
}

// src/types/common.ts
export interface SearchParamsProps {
  [key: string]: string | string[] | undefined
}