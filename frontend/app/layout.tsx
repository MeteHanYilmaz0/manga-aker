import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FrameFlow — Görsellerden Animasyon Üret",
  description: "Herhangi bir fotoğrafı yapay zeka ile animasyona dönüştür. Müzik ekle, geçişleri özelleştir, MP4 olarak indir.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}
