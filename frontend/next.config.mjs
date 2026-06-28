/** @type {import('next').NextConfig} */
const nextConfig = {
  // Prevent Next.js from stripping trailing slashes before API rewrites.
  // Without this, /api/events/ → 308 → /api/events → backend 307 → http://backend:8000/api/events/
  // which the browser cannot reach (Docker-internal hostname).
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        // BACKEND_URL is set to http://backend:8000 inside Docker (service name).
        // Falls back to localhost for running outside Docker.
        destination: `${process.env.BACKEND_URL || "http://localhost:8000"}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
