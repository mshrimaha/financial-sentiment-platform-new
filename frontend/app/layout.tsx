import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";
import { ToastProvider } from "@/components/Toast";
import { MotionRoot } from "@/components/Motion";

export const metadata: Metadata = {
  title: "FinSentinel — Financial Sentiment & Multimodal Text Analytics",
  description:
    "Financial sentiment and affect analytics platform spanning financial text, investor emojis, OCR-extracted image text, spoken audio emotion, and bounded video review.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-canvas font-sans text-zinc-200 antialiased selection:bg-zinc-200/20 selection:text-white">
        <MotionRoot>
          <AuthProvider>
            <ToastProvider>{children}</ToastProvider>
          </AuthProvider>
        </MotionRoot>
      </body>
    </html>
  );
}
