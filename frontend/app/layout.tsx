import './globals.css';
import localFont from 'next/font/local';
const aeonik = localFont({
  src: [
    { path: './fonts/Aeonik-Light.otf', weight: '300', style: 'normal' },
    { path: './fonts/Aeonik-LightItalic.otf', weight: '300', style: 'italic' },
    { path: './fonts/Aeonik-MediumItalic.otf', weight: '500', style: 'italic' },
    { path: './fonts/Aeonik-BoldItalic.otf', weight: '700', style: 'italic' },
    { path: './fonts/Aeonik-BlackItalic.otf', weight: '900', style: 'italic' },
    { path: './fonts/Aeonik-Regular.otf', weight: '400', style: 'normal' },
    { path: './fonts/Aeonik-Medium.otf', weight: '500', style: 'normal' },
    { path: './fonts/Aeonik-Bold.otf', weight: '700', style: 'normal' },
    { path: './fonts/Aeonik-Black.otf', weight: '900', style: 'normal' },
  ],
  variable: '--font-aeonik',
  display: 'swap',
});
import type {Viewport} from 'next';
export const viewport:Viewport={width:'device-width',initialScale:1,viewportFit:'cover',themeColor:'#F7F4EC'};
export const metadata = { title: 'Pennywise · Your money, in perspective', description: 'Private daily finances, budgets and a clearer plan for your future.' };
export default function Layout({children}:{children:React.ReactNode}) { return <html lang="en" className={aeonik.variable}><body className={aeonik.className}>{children}</body></html>; }
