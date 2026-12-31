import type { NextConfig } from "next";

import { getBackendOrigin } from "./src/shared/api/backend-origin";

const nextConfig: NextConfig = {
  agentRules: false,
  output: "standalone",
  poweredByHeader: false,
  async headers() {
    const scripts = process.env.NODE_ENV === "development"
      ? "script-src 'self' 'unsafe-inline' 'unsafe-eval'"
      : "script-src 'self' 'unsafe-inline'";
    const policy = [
      "default-src 'self'", scripts, "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data:", "object-src 'none'", "frame-ancestors 'none'",
      "base-uri 'self'", "form-action 'self'",
    ].join("; ");
    const privateHeaders = [
      { key: "Cache-Control", value: "private, no-store" },
      { key: "Content-Security-Policy", value: policy },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      { key: "Referrer-Policy", value: "no-referrer" },
      { key: "X-Robots-Tag", value: "noindex" },
    ];
    return [
      "/login", "/register", "/verify-email", "/forgot-password", "/reset-password", "/confirm-email",
      "/account/:path*", "/agent/profile", "/admin/:path*", "/assistant", "/catalog",
      "/properties/:path*", "/",
    ].map((source) => ({
      source,
      headers: privateHeaders,
    }));
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${getBackendOrigin()}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
