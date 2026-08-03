import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { headers } from "next/headers";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host = requestHeaders.get("x-forwarded-host") ?? requestHeaders.get("host") ?? "localhost:3000";
  const protocol = requestHeaders.get("x-forwarded-proto") ?? (host.startsWith("localhost") ? "http" : "https");
  const previewImage = `${protocol}://${host}/og.png`;

  return {
    title: "XtalFlow · 研发决策与知识治理中枢",
    description: "将飞书研发会议转换为有证据、可审批、可执行、可追溯的实验决策包。",
    openGraph: {
      title: "XtalFlow · 研发决策与知识治理中枢",
      description: "把讨论变成可执行的实验决策。",
      images: [{ url: previewImage, width: 1536, height: 1024, alt: "XtalFlow 公开演示" }],
    },
    twitter: { card: "summary_large_image", images: [previewImage] },
  };
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="zh-CN"><body className={`${geistSans.variable} ${geistMono.variable}`}>{children}</body></html>;
}
