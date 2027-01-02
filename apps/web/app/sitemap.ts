import type { MetadataRoute } from "next";
import { apiFetch, type PaginatedCompetitionsDTO } from "@/lib/api-client";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = (process.env.NEXT_PUBLIC_SITE_URL || "https://acdp-platform.vercel.app").replace(/\/+$/, "");
  const now = new Date();

  const staticEntries: MetadataRoute.Sitemap = [
    { url: `${siteUrl}/`, lastModified: now, changeFrequency: "daily", priority: 1.0 },
    { url: `${siteUrl}/competitions`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${siteUrl}/dashboard`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${siteUrl}/copilot`, lastModified: now, changeFrequency: "weekly", priority: 0.7 },
    { url: `${siteUrl}/teams`, lastModified: now, changeFrequency: "weekly", priority: 0.6 },
  ];

  try {
    const res = await apiFetch<PaginatedCompetitionsDTO>("/api/v1/competitions?page_size=100", {
      next: { revalidate: 300 },
    });
    const compEntries: MetadataRoute.Sitemap = res.items.map((item) => ({
      url: `${siteUrl}/competitions/${item.competition_key}`,
      lastModified: now,
      changeFrequency: "weekly",
      priority: 0.75,
    }));
    return [...staticEntries, ...compEntries];
  } catch {
    return staticEntries;
  }
}
