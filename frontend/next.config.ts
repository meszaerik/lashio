import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1"],
  devIndicators: false,
  experimental: {
    proxyClientMaxBodySize: "32mb",
  },
  reactStrictMode: true,
};

export default nextConfig;
