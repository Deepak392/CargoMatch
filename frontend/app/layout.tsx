import type {Metadata, Viewport} from "next";
import "./globals.css";
import "./cargomatch.css";
import Shell from "../components/Shell";
export const metadata: Metadata = {title: "CargoMatch", description: "Evidence-led provider matching for fragile and high-value shipments across Indian cities",
  manifest: "/manifest.webmanifest", icons: {
    icon: {url: "/cargomatch-mark.svg", sizes: "any", type: "image/svg+xml"},
    apple: {url: "/app-icon-blue-192.png?v=2", sizes: "192x192", type: "image/png"},
  }};
export const viewport: Viewport = {themeColor: "#102a4c"};
export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body><Shell>{children}</Shell></body></html>;
}
