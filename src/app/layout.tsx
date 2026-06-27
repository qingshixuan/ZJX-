import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "汽车销售经营分析 Agent",
  description: "上传表格后，以对话方式查看汽车销售经营结论、归因和改善建议。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
