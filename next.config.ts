import type { NextConfig } from "next";
import { withWorkflow } from "workflow/next";

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  devIndicators: false,
  async rewrites() {
    const backend = (
      process.env.API_BASE_URL ||
      (process.env.VERCEL
        ? "https://sakos-production.up.railway.app"
        : "http://127.0.0.1:8000")
    ).replace(/\/$/, "");
    const url = new URL(backend);
    if (
      !["https:", "http:"].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.search ||
      url.hash ||
      url.pathname !== "/"
    ) {
      throw new Error(
        "API_BASE_URL must be a backend HTTP(S) origin without credentials or a path.",
      );
    }
    if (process.env.VERCEL && url.protocol !== "https:") {
      throw new Error(
        "Set API_BASE_URL to the Railway HTTPS origin in Vercel before building.",
      );
    }
    return [
      {
        source: "/api/:path*",
        destination: `${backend}/api/:path*`,
      },
      {
        source: "/mcp/:path*",
        destination: `${backend}/mcp/:path*`,
      },
      { source: "/health", destination: `${backend}/health` },
    ];
  },
};

export default withWorkflow(nextConfig);
