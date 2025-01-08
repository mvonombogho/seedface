// src/app/(site)/products/page.tsx
import { client } from '@/lib/sanity'
import ProductGrid from '@/components/products/ProductGrid'
import ProductFilters from '@/components/products/ProductFilters'
import type { SearchParamsProps } from '@/types/common'

interface PageProps {
  searchParams: SearchParamsProps
}

async function getProducts(category?: string) {
  const query = `*[_type == "product" ${
    category ? `&& category == "${category}"` : ''
  }] {
    _id,
    name,
    slug,
    price,
    description,
    category,
    images,
    stock,
    featured
  }`
  
  return client.fetch(query)
}

export default async function ProductsPage({
  searchParams,
}: PageProps) {
  const products = await getProducts(searchParams?.category)

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-3xl font-bold">
          {searchParams?.category 
            ? `${searchParams.category} Products` 
            : 'All Products'
          }
        </h1>
      </div>

      <div className="flex gap-8">
        <aside className="w-64 hidden md:block">
          <ProductFilters />
        </aside>

        <main className="flex-1">
          <ProductGrid products={products} />
        </main>
      </div>
    </div>
  )
}