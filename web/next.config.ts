import type { NextConfig } from "next";
import { BACKEND_URL } from "./lib/backend";

const nextConfig: NextConfig = {
  // Passes /api on to the Python API on your own computer. On Vercel, vercel.json does this.
  rewrites: async () => [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }],
  // Reading a new layout can take over a minute when the free AI model is slow. The default is 30 seconds.
  experimental: { proxyTimeout: 120_000 },
};

export default nextConfig;
