import { fileURLToPath } from "node:url";

const appRoot = fileURLToPath(new URL(".", import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // The badge would cover the bottom of the sidebar.
  devIndicators: false,
  // `next dev` answers only localhost by default, and the page never loads on this address.
  allowedDevOrigins: ["127.0.0.1"],
  // The Docker image ships only the files the server needs. `next start` uses the normal build.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // Stops Next.js from guessing the project root from lockfiles in parent folders.
  outputFileTracingRoot: appRoot,
  turbopack: { root: appRoot },
};

export default nextConfig;
