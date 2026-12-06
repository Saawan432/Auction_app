import React from 'react';
import { Redirect, Route } from 'react-router-dom';
import {
  IonApp,
  IonIcon,
  IonLabel,
  IonRouterOutlet,
  IonTabBar,
  IonTabButton,
  IonTabs,
  setupIonicReact,
} from '@ionic/react';
import { IonReactRouter } from '@ionic/react-router';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { hammerOutline, heartOutline, personOutline, receiptOutline, storefrontOutline } from 'ionicons/icons';

import { HomePage } from '@/pages/HomePage';
import { AuctionDetailPage } from '@/pages/AuctionDetailPage';
import { LoginPage } from '@/pages/LoginPage';
import { RegisterPage } from '@/pages/RegisterPage';
import { WatchlistPage } from '@/pages/WatchlistPage';
import { OrdersPage } from '@/pages/OrdersPage';
import { SellerDashboardPage } from '@/pages/SellerDashboardPage';
import { AdminDashboardPage } from '@/pages/AdminDashboardPage';
import { NotificationsPage } from '@/pages/NotificationsPage';
import { ProfilePage } from '@/pages/ProfilePage';
import { VerifyEmailPage } from '@/pages/VerifyEmailPage';
import { ForgotPasswordPage } from '@/pages/ForgotPasswordPage';
import { useNotificationsWebSocket } from '@/hooks/useLiveSockets';
import { useAuthStore } from '@/store/useAuthStore';

setupIonicReact({ mode: 'ios' });

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
    },
  },
});

const AppRoutes: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  useNotificationsWebSocket();

  return (
    <IonTabs>
      <IonRouterOutlet>
        <Route exact path="/marketplace" component={HomePage} />
        <Route exact path="/auctions/:id" component={AuctionDetailPage} />
        <Route exact path="/login" component={LoginPage} />
        <Route exact path="/register" component={RegisterPage} />
        <Route exact path="/verify-email" component={VerifyEmailPage} />
        <Route exact path="/forgot-password" component={ForgotPasswordPage} />
        <Route
          exact
          path="/watchlist"
          render={() => (user ? <WatchlistPage /> : <Redirect to="/login" />)}
        />
        <Route
          exact
          path="/orders"
          render={() => (user ? <OrdersPage /> : <Redirect to="/login" />)}
        />
        <Route
          exact
          path="/notifications"
          render={() => (user ? <NotificationsPage /> : <Redirect to="/login" />)}
        />
        <Route
          exact
          path="/profile"
          render={() => (user ? <ProfilePage /> : <Redirect to="/login" />)}
        />
        <Route
          exact
          path="/seller"
          render={() =>
            user && (user.role === 'seller' || user.role === 'admin') ? (
              <SellerDashboardPage />
            ) : (
              <Redirect to="/marketplace" />
            )
          }
        />
        <Route
          exact
          path="/admin"
          render={() => (user?.role === 'admin' ? <AdminDashboardPage /> : <Redirect to="/marketplace" />)}
        />
        <Route exact path="/">
          <Redirect to="/marketplace" />
        </Route>
        <Route render={() => <Redirect to="/marketplace" />} />
      </IonRouterOutlet>

      <IonTabBar slot="bottom" className="md:hidden border-t border-slate-200 dark:border-slate-800">
        <IonTabButton tab="marketplace" href="/marketplace">
          <IonIcon icon={hammerOutline} />
          <IonLabel>Explore</IonLabel>
        </IonTabButton>
        <IonTabButton tab="watchlist" href={user ? '/watchlist' : '/login'}>
          <IonIcon icon={heartOutline} />
          <IonLabel>Watchlist</IonLabel>
        </IonTabButton>
        <IonTabButton tab="orders" href={user ? '/orders' : '/login'}>
          <IonIcon icon={receiptOutline} />
          <IonLabel>Orders</IonLabel>
        </IonTabButton>
        {(user?.role === 'seller' || user?.role === 'admin') && (
          <IonTabButton tab="seller" href="/seller">
            <IonIcon icon={storefrontOutline} />
            <IonLabel>Seller</IonLabel>
          </IonTabButton>
        )}
        <IonTabButton tab="profile" href={user ? '/profile' : '/login'}>
          <IonIcon icon={personOutline} />
          <IonLabel>{user ? 'Profile' : 'Sign In'}</IonLabel>
        </IonTabButton>
      </IonTabBar>
    </IonTabs>
  );
};

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <IonApp>
      <IonReactRouter>
        <AppRoutes />
      </IonReactRouter>
    </IonApp>
  </QueryClientProvider>
);

export default App;
