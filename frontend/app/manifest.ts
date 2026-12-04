// PWA manifest
export default function manifest() {
  return {
    name: 'GARAGEOS — Autonomous Workshop',
    short_name: 'GARAGEOS',
    description: 'India-first Autonomous Workshop Dispatch Orchestrator',
    start_url: '/',
    display: 'standalone',
    background_color: '#0f172a',
    theme_color: '#0f172a',
    orientation: 'any',
    icons: [
      { src: '/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any maskable' },
      { src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' },
    ],
  };
}
