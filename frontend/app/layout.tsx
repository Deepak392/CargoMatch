import type {Metadata} from "next";
import "./globals.css";
import Shell from "../components/Shell";
export const metadata: Metadata = {title: "CargoMatch", description: "Evidence-led provider matching for fragile and high-value IT equipment in Chennai"};
export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body><Shell>{children}</Shell></body></html>;
}
