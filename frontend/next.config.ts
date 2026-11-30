import type { NextConfig } from "next";

import { getBackendOrigin } from "./src/shared/api/backend-origin";

const nextConfig: NextConfig = {
  agentRules: false,
  output: "standalone",
  poweredByHeader: false,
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
