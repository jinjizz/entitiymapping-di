import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider, createBrowserRouter } from 'react-router-dom'

import { RouteError } from '@propdocs/shared/ui/RouteError'

import '@fontsource-variable/geist'
import '@fontsource-variable/geist-mono'

import './index.css'
import { SiteLayout } from './layout/SiteLayout'
import { AboutPage } from './pages/AboutPage'
import { ContactPage } from './pages/ContactPage'
import { HomePage } from './pages/HomePage'
import { MarketsPage } from './pages/MarketsPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { PropertyPage } from './pages/PropertyPage'

const QUERY_CLIENT = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: false } },
})

const ROUTER = createBrowserRouter([
  {
    element: <SiteLayout />,
    errorElement: <RouteError />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/properties/:id', element: <PropertyPage /> },
      { path: '/about', element: <AboutPage /> },
      { path: '/markets', element: <MarketsPage /> },
      { path: '/contact', element: <ContactPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={QUERY_CLIENT}>
      <RouterProvider router={ROUTER} />
    </QueryClientProvider>
  </StrictMode>,
)
