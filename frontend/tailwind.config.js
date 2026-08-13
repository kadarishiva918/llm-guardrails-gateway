/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      colors: {
        // Primary brand — deep navy/indigo security palette
        brand: {
          50:  '#eef2ff',
          100: '#e0e7ff',
          200: '#c7d2fe',
          300: '#a5b4fc',
          400: '#818cf8',
          500: '#6366f1',
          600: '#4f46e5',
          700: '#4338ca',
          800: '#3730a3',
          900: '#312e81',
        },
        // Sidebar / shell navy
        navy: {
          50:  '#eef1f8',
          100: '#d5dcee',
          200: '#adb9dd',
          300: '#7d92c9',
          400: '#556fb7',
          500: '#3a54a5',
          600: '#2d4290',
          700: '#1f3070',
          800: '#142052',
          900: '#0d1526',
          950: '#080e1b',
        },
        // Guardrail surface colors (dark-theme)
        surface: {
          DEFAULT: '#131929',
          muted:   '#0a0f1e',
          card:    '#141c2e',
          border:  'rgba(255,255,255,0.08)',
          'border-strong': 'rgba(255,255,255,0.15)',
        },
        text: {
          primary:   '#f1f5f9',
          secondary: '#94a3b8',
          tertiary:  '#475569',
        },
        // Risk level tokens
        risk: {
          blocked: '#ef4444',
          'blocked-bg': 'rgba(239,68,68,0.12)',
          'blocked-border': 'rgba(239,68,68,0.25)',
          retried: '#f59e0b',
          'retried-bg': 'rgba(245,158,11,0.12)',
          'retried-border': 'rgba(245,158,11,0.25)',
          passed: '#10b981',
          'passed-bg': 'rgba(16,185,129,0.12)',
          'passed-border': 'rgba(16,185,129,0.25)',
        },
        // Cyan accent for active/live indicators
        cyan: {
          400: '#22d3ee',
          500: '#06b6d4',
          600: '#0891b2',
        },
      },
      boxShadow: {
        card:       '0 1px 3px 0 rgba(0,0,0,0.3), 0 1px 2px -1px rgba(0,0,0,0.3)',
        'card-hover':'0 8px 24px rgba(0,0,0,0.4), 0 2px 8px rgba(0,0,0,0.3)',
        panel:      '0 0 0 1px rgba(255,255,255,0.06), 0 8px 32px rgba(0,0,0,0.4)',
        glow:       '0 0 20px rgba(99,102,241,0.3)',
        'glow-cyan':'0 0 20px rgba(34,211,238,0.25)',
        'glow-red': '0 0 16px rgba(239,68,68,0.3)',
        'glow-green':'0 0 16px rgba(16,185,129,0.25)',
        inner:      'inset 0 1px 0 rgba(255,255,255,0.05)',
      },
      backgroundImage: {
        'grid-pattern':
          'linear-gradient(rgba(255,255,255,0.02) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.02) 1px, transparent 1px)',
        'gradient-brand':
          'linear-gradient(135deg, #4f46e5 0%, #06b6d4 100%)',
        'gradient-navy':
          'linear-gradient(180deg, #0d1526 0%, #080e1b 100%)',
        'gradient-card':
          'linear-gradient(135deg, rgba(255,255,255,0.04) 0%, rgba(255,255,255,0.01) 100%)',
        'gradient-red':
          'linear-gradient(135deg, rgba(239,68,68,0.15) 0%, rgba(239,68,68,0.05) 100%)',
        'gradient-amber':
          'linear-gradient(135deg, rgba(245,158,11,0.15) 0%, rgba(245,158,11,0.05) 100%)',
        'gradient-green':
          'linear-gradient(135deg, rgba(16,185,129,0.15) 0%, rgba(16,185,129,0.05) 100%)',
        'gradient-blue':
          'linear-gradient(135deg, rgba(99,102,241,0.15) 0%, rgba(99,102,241,0.05) 100%)',
      },
      keyframes: {
        'fade-in': {
          '0%':   { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in-right': {
          '0%':   { opacity: '0', transform: 'translateX(-12px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        'slide-in': {
          '0%':   { opacity: '0', transform: 'translateX(-8px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        'pulse-dot': {
          '0%, 100%': { opacity: '1', transform: 'scale(1)' },
          '50%':      { opacity: '0.5', transform: 'scale(0.8)' },
        },
        'glow-pulse': {
          '0%, 100%': { boxShadow: '0 0 8px rgba(16,185,129,0.4)' },
          '50%':      { boxShadow: '0 0 20px rgba(16,185,129,0.8)' },
        },
        'spin-slow': {
          from: { transform: 'rotate(0deg)' },
          to:   { transform: 'rotate(360deg)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'scale-in': {
          '0%':   { opacity: '0', transform: 'scale(0.95)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
        'bar-fill': {
          '0%':   { width: '0%' },
          '100%': { width: '100%' },
        },
      },
      animation: {
        'fade-in':      'fade-in 0.4s ease-out both',
        'fade-in-right':'fade-in-right 0.35s ease-out both',
        'slide-in':     'slide-in 0.3s ease-out both',
        'pulse-dot':    'pulse-dot 2s ease-in-out infinite',
        'glow-pulse':   'glow-pulse 2.5s ease-in-out infinite',
        'spin-slow':    'spin-slow 1.2s linear infinite',
        shimmer:        'shimmer 2s linear infinite',
        'scale-in':     'scale-in 0.25s ease-out both',
        'bar-fill':     'bar-fill 1s ease-out both',
      },
    },
  },
  plugins: [],
}
