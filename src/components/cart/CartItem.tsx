// src/components/cart/CartItem.tsx
import Image from 'next/image';
import { Minus, Plus, Trash2 } from 'lucide-react';
import { useCart } from '@/context/store'; 
import { formatCurrency } from '@/utils/formatters'; 
import { urlFor } from '@/lib/sanity'; 

interface CartItemProps {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  item: any;
}

export default function CartItem({ item }: CartItemProps) {
  const { updateQuantity, removeItem } = useCart();

  return (
    <div className="flex items-center gap-4 py-4 border-b">
      <div className="relative w-24 h-24">
        <Image
          src={urlFor(item.images[0]).url()}
          alt={item.name}
          fill
          className="object-cover rounded"
        />
      </div>

      <div className="flex-1">
        <h3 className="font-semibold">{item.name}</h3>
        <p className="text-gray-600">{formatCurrency(item.price)}</p>
      </div>

      <div className="flex items-center gap-2">
        <button
          onClick={() => updateQuantity(item._id, Math.max(0, item.quantity - 1))}
          className="p-1"
        >
          <Minus size={16} />
        </button>
        <span className="w-8 text-center">{item.quantity}</span>
        <button
          onClick={() => updateQuantity(item._id, item.quantity + 1)}
          className="p-1"
        >
          <Plus size={16} />
        </button>
      </div>

      <button
        onClick={() => removeItem(item._id)}
        className="p-2 text-red-500 hover:text-red-700"
      >
        <Trash2 size={20} />
      </button>
    </div>
  );
}