import { fileURLToPath, URL } from 'node:url'

import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import type { FileImporter } from 'sass-embedded'
import { defineConfig, loadEnv } from 'vite'

// sass 不走 vite 的 resolve.alias，需单独注册：让 scss 里 @use "@/styles/..." 生效
const sassAliasImporter: FileImporter<'sync'> = {
  findFileUrl(url) {
    if (!url.startsWith('@/')) return null
    return new URL(`./src/${url.slice(2)}`, import.meta.url)
  }
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    // 生产挂在 /orchard/ 子路径（1Panel nginx）；开发态仍是根路径 + /api 代理
    base: mode === 'production' ? '/orchard/' : '/',
    plugins: [
      react(),
      babel({ presets: [reactCompilerPreset()] })
    ],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url))
      }
    },
    css: {
      modules: { localsConvention: 'camelCaseOnly' },
      preprocessorOptions: {
        scss: {
          importers: [sassAliasImporter]
        }
      }
    },
    server: {
      port: 5173,
      host: true,
      watch: { ignored: ['**/.temp/**'] },
      // 本地开发代理：前端 /api 与后端同源，避免跨域问题
      proxy: {
        '/api': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true
        }
      }
    },
    preview: {
      port: 5173,
      proxy: {
        '/api': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true
        }
      }
    },
    build: {
      target: 'es2022',
      sourcemap: false,
      chunkSizeWarningLimit: 1024,
      rollupOptions: {
        output: {
          // Vite 8 默认 oxc 压缩，此处覆盖以剔除生产环境的 console/debugger
          minify: {
            compress: { dropConsole: true, dropDebugger: true },
            mangle: true
          },
          manualChunks(id) {
            if (!id.includes('node_modules')) return undefined
            if (id.includes('echarts') || id.includes('zrender')) return 'vendor-echarts'
            if (id.includes('@arco-design')) return 'vendor-arco'
            if (id.includes('/react/') || id.includes('/react-dom/') || id.includes('/scheduler/')) return 'vendor-react'
            return undefined
          },
        }
      }
    },
    envPrefix: 'VITE_',
    clearScreen: false
  }
})
