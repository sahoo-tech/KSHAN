import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { ShopkeeperTransactionWorkbench } from '@/features/transactions/ShopkeeperTransactionWorkbench';

export const ShopTransactionDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();

  if (!id) return null;

  return (
    <div className="space-y-4">
      <Link
        to="/shop/transactions"
        className="inline-flex items-center gap-1.5 text-xs uppercase tracking-[0.14em] text-[#30312E]/70 hover:text-[#20211F]"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Transactions
      </Link>
      <ShopkeeperTransactionWorkbench transactionId={id} />
    </div>
  );
};
