import './globals.css';
import type {Viewport} from 'next';
export const viewport:Viewport={width:'device-width',initialScale:1,viewportFit:'cover',themeColor:'#507249'};
export const metadata = { title: 'Pennywise · Your money, in perspective', description: 'Private daily finances, budgets and a clearer plan for your future.' };
export default function Layout({children}:{children:React.ReactNode}) { return <html lang="en"><body>{children}</body></html>; }
