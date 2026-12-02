import type { Metadata, Viewport } from "next";
import { Cinzel, Inter, Kavivanar, Noto_Sans_Tamil } from "next/font/google";
import Script from "next/script";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const notoTamil = Noto_Sans_Tamil({
  subsets: ["tamil"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-tamil",
  display: "swap",
});

const kavivanar = Kavivanar({
  subsets: ["tamil"],
  weight: ["400"],
  variable: "--font-kavivanar",
  display: "swap",
});

const cinzel = Cinzel({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-ringbearer",
  display: "swap",
});

export const metadata: Metadata = {
  title: "SiddhaGPT — Tamil-First Siddha Medical AI",
  description:
    "Mobile-first conversational learning assistant for BSMS Siddha medicine students.",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "SiddhaGPT",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
  themeColor: "#fafafa",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="ta"
      className={`${inter.variable} ${notoTamil.variable} ${kavivanar.variable} ${cinzel.variable}`}
    >
      <body>
        <Script src="https://cdn.tailwindcss.com" strategy="beforeInteractive" />
        {children}
      </body>
    </html>
  );
}
