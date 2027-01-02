import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Đội thi của tôi",
};

export default function TeamsLayout({ children }: { children: ReactNode }) {
  return children;
}
