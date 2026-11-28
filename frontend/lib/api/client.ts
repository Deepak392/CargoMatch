export type Health = {status: "ok" | "degraded"; dependencies: Record<string,string>};
export const apiUrl = (base:string, path:string) => `${base.replace(/\/$/, "")}/${path.replace(/^\//, "")}`;
export async function getHealth(): Promise<Health> {
  const response = await fetch(apiUrl(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000", "health"), {cache:"no-store",signal:AbortSignal.timeout(20000)});
  if (!response.ok && response.status !== 503) throw new Error("API unavailable");
  return response.json();
}
