import { Navigate, Route, Routes, useLocation } from 'react-router';
import { CartProvider } from './cart';
import { Layout } from './components/Layout';
import { ErrorBox, Spinner } from './components/ui';
import { CartPage } from './pages/CartPage';
import { CatalogPage } from './pages/CatalogPage';
import { DebtPage } from './pages/DebtPage';
import { LoginPage } from './pages/LoginPage';
import { OrderDetailPage } from './pages/OrderDetailPage';
import { OrdersPage } from './pages/OrdersPage';
import { useMe } from './session';

export default function App() {
  const me = useMe();
  const loc = useLocation();

  if (me.isPending) return <Spinner full />;
  if (me.isError) return <ErrorBox error={me.error} retry={() => void me.refetch()} />;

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
          <Route path="/" element={<Navigate to="/orders" replace />} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/orders/:id" element={<OrderDetailPage />} />
          <Route path="/debt" element={<DebtPage />} />
          <Route path="/catalog" element={<CatalogPage />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/login" element={<Navigate to="/orders" replace />} />
          <Route path="*" element={<Navigate to="/orders" replace />} />
        </Route>
      </Routes>
    </CartProvider>
  );
}
