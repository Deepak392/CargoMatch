import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {title:"CargoMatch",description:"Specialised logistics recommendation prototype"};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{children}</body></html>}
