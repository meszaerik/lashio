import type { Metadata, Viewport } from "next";
import { BottomNavigation } from "@/components/BottomNavigation";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Lashio",
    template: "%s | Lashio",
  },
  description: "Mobil webapp muszempilla styling szakmai munkafolyamatokhoz.",
  applicationName: "Lashio",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    title: "Lashio",
    statusBarStyle: "default",
  },
  formatDetection: {
    telephone: false,
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  colorScheme: "light dark",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F7FAF6" },
    { media: "(prefers-color-scheme: dark)", color: "#0F281A" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="hu">
      <body>
        {children}
        <BottomNavigation />
      </body>
    </html>
  );
}
