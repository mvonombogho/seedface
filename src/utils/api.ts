// src/utils/api.ts
import axios from 'axios'

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3000/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

export const fetchProducts = async (category?: string) => {
  try {
    const response = await api.get('/products', {
      params: { category },
    })
    return response.data
  } catch (error) {
    console.error('Error fetching products:', error)
    throw error
  }
}

export default api