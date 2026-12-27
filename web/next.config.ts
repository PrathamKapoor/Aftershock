import type { NextConfig } from "next";

import { existsSync, writeFileSync } from "node:fs";

const hasFont = existsSync("node_modules/@fontsource-variable/manrope");
writeFileSync(
  "src/app/font.css",
  hasFont
    ? '@import "@fontsource-variable/manrope";'
    : "/* Offline build uses system fonts */",
);

const nextConfig: NextConfig = {
  experimental: { cpus: 2 },
  output: "export",
  trailingSlash: true,
};

export default nextConfig;
