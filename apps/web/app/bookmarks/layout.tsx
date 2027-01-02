import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Cuộc thi đã lưu",
};

export default function BookmarksLayout({ children }: { children: ReactNode }) {
  return children;
}
