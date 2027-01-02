import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Hồ sơ Mini-CV",
};

export default function ProfileLayout({ children }: { children: ReactNode }) {
  return children;
}
