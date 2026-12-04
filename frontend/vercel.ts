import { deploymentEnv, routes, type VercelConfig } from '@vercel/config/v1'

const origin = process.env.RENDER_API_ORIGIN
if (!origin || !/^https:\/\/[a-z0-9-]+\.onrender\.com\/?$/.test(origin)) {
  throw new Error('Set RENDER_API_ORIGIN to the HTTPS onrender.com service origin.')
}

export const config: VercelConfig = {
  framework: 'vite',
  installCommand: 'npm ci',
  buildCommand: 'npm run build',
  outputDirectory: 'dist',
  proxy: {
    entrypoint: 'proxy.ts',
    matcher: ['/api/auth/login', '/api/auth/register'],
  },
  rewrites: [
    routes.rewrite('/api/:path*', `${origin.replace(/\/$/, '')}/:path*`, {
      requestHeaders: {
        'x-commonplace-proxy': deploymentEnv('STAGING_PROXY_SECRET'),
      },
    }),
  ],
}
