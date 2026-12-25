import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Navigate, RouterProvider, createBrowserRouter } from 'react-router-dom'

import { ApiError } from '@propdocs/shared/api/client'
import { RouteError } from '@propdocs/shared/ui/RouteError'
import { ToastProvider } from '@propdocs/shared/ui/Toast'

import '@fontsource-variable/geist'
import '@fontsource-variable/geist-mono'

import './index.css'
import { AppShell } from './layout/AppShell'
import { AuditPage } from './pages/AuditPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { EnquiriesPage } from './pages/EnquiriesPage'
import { HelpPage } from './pages/HelpPage'
import { ModelPage } from './pages/ModelPage'
import { HomePage } from './pages/home/HomePage'
import { PropertiesPage } from './pages/properties/PropertiesPage'
import { SignInPage } from './pages/SignInPage'
import { SecondStepPage } from './pages/signin/SecondStepPage'
import { RunsPage } from './pages/runs/RunsPage'
import { SystemPage } from './pages/SystemPage'
import { ConnectorsPage } from './pages/connectors/ConnectorsPage'
import { ReviewPage } from './pages/review/ReviewPage'
import { SettingsPage } from './pages/settings/SettingsPage'
import { WebsiteEditorPage } from './pages/website/WebsiteEditorPage'

// When sign-in is required and the session is missing or expired, any console call answers 401: go sign in.
const toSignIn = (error: unknown) => {
  if (error instanceof ApiError && error.status === 401 && window.location.pathname !== '/signin') {
    window.location.assign('/signin')
  }
}

const QUERY_CLIENT = new QueryClient({
  queryCache: new QueryCache({ onError: toSignIn }),
  mutationCache: new MutationCache({ onError: toSignIn }),
  defaultOptions: {
    queries: {
      staleTime: 5_000,
      refetchOnWindowFocus: true,
      retry: (count, error) => !(error instanceof ApiError && [401, 403].includes(error.status)) && count < 1,
    },
  },
})

const ROUTER = createBrowserRouter([
  { path: '/signin', element: <SignInPage />, errorElement: <RouteError /> },
  { path: '/second-step', element: <SecondStepPage />, errorElement: <RouteError /> },
  {
    element: <AppShell />,
    errorElement: <RouteError />,
    children: [
      { path: '/', element: <HomePage />, handle: { title: 'Home' } },
      { path: '/review', element: <ReviewPage />, handle: { title: 'Review', fullBleed: true } },
      { path: '/documents', element: <DocumentsPage />, handle: { title: 'Documents' } },
      { path: '/properties', element: <PropertiesPage />, handle: { title: 'Properties' } },
      // Old address of the connections page; links and bookmarks still point here.
      { path: '/sources', element: <Navigate to="/connectors" replace /> },
      { path: '/connectors', element: <ConnectorsPage />, handle: { title: 'Sources' } },
      { path: '/website', element: <WebsiteEditorPage />, handle: { title: 'Website editor', fullBleed: true } },
      { path: '/enquiries', element: <EnquiriesPage />, handle: { title: 'Enquiries' } },
      { path: '/help', element: <HelpPage />, handle: { title: 'Help' } },
      { path: '/settings', element: <SettingsPage />, handle: { title: 'Settings' } },
      { path: '/jobs', element: <RunsPage />, handle: { title: 'Runs' } },
      { path: '/model', element: <ModelPage />, handle: { title: 'Matching' } },
      { path: '/audit', element: <AuditPage />, handle: { title: 'Activity' } },
      { path: '/system', element: <SystemPage />, handle: { title: 'System health' } },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ToastProvider>
      <QueryClientProvider client={QUERY_CLIENT}>
        <RouterProvider router={ROUTER} />
      </QueryClientProvider>
    </ToastProvider>
  </StrictMode>,
)
