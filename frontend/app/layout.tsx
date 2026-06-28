import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Dreamlashes ONE",
    template: "%s | Dreamlashes ONE",
  },
  description: "Mobil webapp muszempilla styling szakmai munkafolyamatokhoz.",
  applicationName: "Dreamlashes ONE",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    title: "Dreamlashes ONE",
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
      <body>{children}</body>
    </html>
  );
}
