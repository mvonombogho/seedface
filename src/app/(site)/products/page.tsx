import { client } from '@/lib/sanity'
import ProductGrid from '@/components/products/ProductGrid'
import ProductFilters from '@/components/products/ProductFilters'
import { motion } from 'framer-motion'

interface SearchParams {
  category?: string
  price?: string
  inStock?: string
  search?: string
}

async function getProducts(params: SearchParams) {
  const { category, price, inStock, search } = params
  
  let filters = []
  
  if (category) {
    filters.push(`category == "${category}"`)
  }
  
  if (price) {
    const [min, max] = price.split('-').map(Number)
    filters.push(`price >= ${min} && price <= ${max}`)
  }
  
  if (inStock === 'true') {
    filters.push('stock > 0')
  }
  
  if (search) {
    filters.push(`(name match "*${search}*" || description match "*${search}*")`)
  }

  const filterString = filters.length > 0 
    ? `&& ${filters.join(' && ')}` 
    : ''

  const query = `*[_type == "product" ${filterString}] | order(featured desc) {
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
}: {
  searchParams: SearchParams
}) {
  const products = await getProducts(searchParams)
  
  let title = 'All Products'
  if (searchParams.category) {
    title = `${searchParams.category} Products`
  } else if (searchParams.search) {
    title = `Search results for "${searchParams.search}"`
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-3xl font-bold">{title}</h1>
        <p className="text-gray-600">{products.length} products found</p>
      </div>

      <div className="flex flex-col md:flex-row gap-8">
        <aside className="md:w-64">
          <ProductFilters />
        </aside>

        <main className="flex-1">
          {products.length === 0 ? (
            <div className="text-center py-12">
              <h2 className="text-2xl font-semibold mb-4">No products found</h2>
              <p className="text-gray-600">Try adjusting your filters or search terms</p>
            </div>
          ) : (
            <ProductGrid products={products} />
          )}
        </main>
      </div>
    </div>
  )
}