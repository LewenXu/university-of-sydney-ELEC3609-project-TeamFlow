import { Suspense } from 'react'
import { useLocation } from 'react-router-dom'
import PageLoader from './PageLoader.jsx'

export default function RoutePage({ children }) {
  const { pathname } = useLocation()
  return (
    <Suspense key={pathname} fallback={<PageLoader label="Opening page" />}>
      {children}
    </Suspense>
  )
}
