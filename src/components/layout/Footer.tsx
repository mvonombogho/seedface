import Link from 'next/link'

export default function Footer() {
  return (
    <footer className="bg-gray-50">
      <div className="container mx-auto px-4 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div>
            <h3 className="text-lg font-bold text-primary-600 mb-4">About Seedface</h3>
            <p className="text-gray-600">
              Your premium electronics store for quality gadgets and accessories.
            </p>
          </div>

          <div>
            <h3 className="text-lg font-bold text-primary-600 mb-4">Quick Links</h3>
            <ul className="space-y-2">
              {['Products', 'Blog', 'About', 'Contact'].map((item) => (
                <li key={item}>
                  <Link 
                    href={`/${item.toLowerCase()}`}
                    className="text-gray-600 hover:text-primary-600 transition-colors"
                  >
                    {item}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-lg font-bold text-primary-600 mb-4">Categories</h3>
            <ul className="space-y-2">
              {['Laptops', 'Headphones', 'Monitors', 'Keyboards'].map((item) => (
                <li key={item}>
                  <Link 
                    href={`/products?category=${item.toLowerCase()}`}
                    className="text-gray-600 hover:text-primary-600 transition-colors"
                  >
                    {item}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-lg font-bold text-primary-600 mb-4">Contact</h3>
            <ul className="space-y-2 text-gray-600">
              <li>Email: support@seedface.com</li>
              <li>Phone: (555) 123-4567</li>
              <li>Address: 123 Tech Street, Digital City</li>
            </ul>
          </div>
        </div>

        <div className="border-t mt-12 pt-8 text-center text-gray-600">
          <p>© {new Date().getFullYear()} Seedface. All rights reserved.</p>
        </div>
      </div>
    </footer>
  )
}