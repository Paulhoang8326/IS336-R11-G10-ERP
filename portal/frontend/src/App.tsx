import { Navigate, Route, Routes, useLocation } from 'react-router';
import { CartProvider } from './cart/CartProvider';
import { Layout } from './components/Layout';
import { ErrorBlock, FullPageLoading } from './components/ui';
import { AccountPage } from './pages/AccountPage';
import { CartPage } from './pages/CartPage';
import { CatalogPage } from './pages/CatalogPage';
import { DebtPage } from './pages/DebtPage';
import { LoginPage } from './pages/LoginPage';
import { OrderDetailPage } from './pages/OrderDetailPage';
import { OrdersPage } from './pages/OrdersPage';
import { QuickOrderPage } from './pages/QuickOrderPage';
import { useMe } from './lib/session';

export default function App() {
  const me = useMe();
  const loc = useLocation();

  if (me.isPending) return <FullPageLoading />;
  if (me.isError) return (
      <div className="login">
        <ErrorBlock error={me.error} retry={() => void me.refetch()} />
      </div>
    );

  if (!me.data) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace state={{ from: loc.pathname }} />} />
      </Routes>
    );
  }

  return (
    <CartProvider customerId={me.data.customer.id}>
      <Routes>
        <Route element={<Layout me={me.data} />}>
          <Route path="/" element={<QuickOrderPage />} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/orders/:id" element={<OrderDetailPage />} />
          <Route path="/debt" element={<DebtPage />} />
          <Route path="/catalog" element={<CatalogPage />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/account" element={<AccountPage me={me.data} />} />
          <Route path="/login" element={<Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </CartProvider>
  );
}
