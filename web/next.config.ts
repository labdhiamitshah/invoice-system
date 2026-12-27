import type { NextConfig } from "next";
import { BACKEND_URL } from "./lib/backend";

const nextConfig: NextConfig = {
  // The browser only talks to this site; /api is passed on to the Python API.
  rewrites: async () => [{ source: "/api/:path*", destination: `${BACKEND_URL}/:path*` }],
  // Reading a new layout can take over a minute when the free AI model is slow. The default is 30 seconds.
  experimental: { proxyTimeout: 120_000 },
};

export default nextConfig;
