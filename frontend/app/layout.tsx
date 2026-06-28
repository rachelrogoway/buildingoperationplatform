import type { Metadata } from "next";
import "./globals.css";
import ErrorToast from "@/components/ui/ErrorToast";

export const metadata: Metadata = {
  title: "Building Operation Platform",
  description: "Multi-system building management with AI-driven insights",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {children}
        <ErrorToast />
      </body>
    </html>
  );
}
