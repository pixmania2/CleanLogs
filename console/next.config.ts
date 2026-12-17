import type { NextConfig } from "next";

// A static site: the public demo replays saved incidents and needs no server.
const nextConfig: NextConfig = {
  output: "export",
};

export default nextConfig;
