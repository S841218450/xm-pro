import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from '@/App'
import { ArcoProvider } from '@/components/ArcoProvider'
import '@/assets/styles/index.scss'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ArcoProvider>
      <App />
    </ArcoProvider>
  </StrictMode>,
)
