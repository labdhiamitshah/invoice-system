import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { BACKEND_URL } from "./backend";

/** Read from the Python API as the logged-in visitor. */
export async function load<T>(path: string): Promise<T> {
  const session = (await cookies()).get("session")?.value ?? "";
  const response = await fetch(`${BACKEND_URL}/api${path}`, { headers: { cookie: `session=${session}` }, cache: "no-store" });
  if (response.status === 401) redirect("/login");
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error(`Invoice service returned ${response.status}`);
  return response.json();
}
