import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from '@/App'
import { ArcoProvider } from '@/components/ArcoProvider'
// MiSans 可变字体切片（免费商用可再分发）：全端统一中文字形，仅加载页面用到的切片
import 'misans/lib/Normal/MiSansVF.min.css'
import '@/assets/styles/index.scss'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ArcoProvider>
      <App />
    </ArcoProvider>
  </StrictMode>,
)
