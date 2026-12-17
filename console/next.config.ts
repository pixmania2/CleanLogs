import type { NextConfig } from "next";

// A static site: the public demo replays saved incidents and needs no server.
const nextConfig: NextConfig = {
  output: "export",
  // Every page is a folder with its own index.html, which any static host can serve.
  trailingSlash: true,
};

export default nextConfig;
