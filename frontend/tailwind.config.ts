import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Editorial Ink + Warm Forest Teal accent
        primary: '#1F5E5B',
        'on-primary': '#FAF9F6',
        'primary-hover': '#174A48',
        'primary-container': '#E6F1EF',
        'on-primary-container': '#133E3C',
        accent: '#B45309',
        'on-accent': '#FAF9F6',
        'accent-container': '#F5ECE1',
        'on-accent-container': '#7C3A06',

        // Physical Archival Paper & Highlighter
        'notebook-paper': '#FCF9F2',
        'notebook-paper-dark': '#1E1D1A',
        'notebook-rule': '#E2DCD0',
        'notebook-margin': '#D9938B',
        highlighter: '#FEF0A0',
        'on-highlighter': '#1A1816',
        'sticky-tip': '#FBF4E4',
        'sticky-tip-accent': '#C47F17',
        'on-sticky-tip': '#4A2C0A',

        // Semantic Status (warm, desaturated, editorial)
        'quota-healthy': '#2E7D5B',
        'quota-warning': '#B45309',
        'quota-critical': '#B4233B',
        success: '#2E7D5B',
        'on-success': '#FAF9F6',
        'success-container': '#E7F3ED',
        'on-success-container': '#174531',
        warning: '#B45309',
        'on-warning': '#1C1500',
        'warning-container': '#FBF0DC',
        'on-warning-container': '#6B3607',
        error: '#B4233B',
        'on-error': '#FAF9F6',
        'error-container': '#FCE8EC',
        'on-error-container': '#6E1424',

        // Warm Editorial Light Surfaces
        'light-surface': '#F7F5F0',
        'light-surface-container-low': '#FFFFFF',
        'light-surface-container': '#F1EEE8',
        'light-surface-container-high': '#E8E4DB',
        'light-on-surface': '#1A1816',
        'light-on-surface-variant': '#666058',
        'light-outline': '#8A8277',
        'light-outline-variant': '#E3DED5',

        // Warm Obsidian Dark Surfaces
        'dark-surface': '#131210',
        'dark-surface-container-low': '#1B1A17',
        'dark-surface-container': '#23221E',
        'dark-surface-container-high': '#2D2B26',
        'dark-on-surface': '#F0ECE3',
        'dark-on-surface-variant': '#9E978D',
        'dark-outline': '#6E685F',
        'dark-outline-variant': '#2E2B25',
      },
      borderRadius: {
        sm: '6px',
        DEFAULT: '8px',
        md: '10px',
        lg: '14px',
        xl: '18px',
        full: '9999px',
      },
      boxShadow: {
        subtle: '0 1px 2px 0 rgba(26, 24, 22, 0.04)',
        card: '0 1px 3px 0 rgba(26, 24, 22, 0.06), 0 1px 2px -1px rgba(26, 24, 22, 0.04)',
        paper: '0 12px 32px -12px rgba(26, 24, 22, 0.14), 0 2px 6px -1px rgba(26, 24, 22, 0.06)',
        elevated: '0 12px 28px -8px rgba(26, 24, 22, 0.12), 0 4px 10px -4px rgba(26, 24, 22, 0.06)',
      },
      fontFamily: {
        headline: ['"Newsreader"', 'Georgia', 'serif'],
        title: ['"Inter"', 'system-ui', 'sans-serif'],
        body: ['"Inter"', 'system-ui', 'sans-serif'],
        label: ['"Inter"', 'system-ui', 'sans-serif'],
        handwritten: ['"Kalam"', 'cursive'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['30px', { lineHeight: '36px', letterSpacing: '-0.02em', fontWeight: '500' }],
        'headline-md': ['22px', { lineHeight: '28px', letterSpacing: '-0.015em', fontWeight: '500' }],
        'title-lg': ['16px', { lineHeight: '22px', letterSpacing: '-0.01em', fontWeight: '600' }],
        'title-md': ['14px', { lineHeight: '20px', letterSpacing: '-0.005em', fontWeight: '600' }],
        'body-md': ['14px', { lineHeight: '22px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '19px', fontWeight: '400' }],
        'label-lg': ['13px', { lineHeight: '18px', fontWeight: '500' }],
        'label-md': ['12px', { lineHeight: '16px', letterSpacing: '0.005em', fontWeight: '500' }],
        'label-sm': ['11px', { lineHeight: '14px', letterSpacing: '0.04em', fontWeight: '600' }],
        'handwritten-lg': ['23px', { lineHeight: '32px', fontWeight: '700' }],
        'handwritten-md': ['16.5px', { lineHeight: '32px', fontWeight: '400' }],
        'mono-sm': ['11.5px', { lineHeight: '16px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '160ms',
        'surface-enter': '220ms',
      },
      transitionTimingFunction: {
        'state-change': 'cubic-bezier(0.22, 1, 0.36, 1)',
        'surface-enter': 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
    },
  },
  plugins: [],
};

export default config;
